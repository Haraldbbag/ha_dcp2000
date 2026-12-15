"""End-to-end tests of the protocol client against the simulator (no HA needed)."""

import asyncio
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fake_dcp  # noqa: E402,F401  (registers the package stub)
from doremi_dcp2000 import protocol as p  # noqa: E402
from doremi_dcp2000.client import DCP2000Client, DCPCommandError, KLVClient, probe_klv  # noqa: E402


def test_frames_match_docs():
    # Examples from DCP2000 API v1.5, section 2.1.2
    assert p.envelope(p.TYPE_S9P, p.s9p_frame(0x2, 0x01)).hex() == "733970200000000300000000200121"
    assert p.envelope(p.TYPE_ALIVE).hex() == "616c69760000000000000000"
    assert p.parse_reply(bytes.fromhex("100111")).is_ack
    # Extended example: classic 24.31.00.01.02.03 -> E2.04.00.31.00.01.02.03 (+checksum)
    assert p.ext_frame(0x2, 0x31, bytes([0, 1, 2, 3]))[:-1].hex() == "e2040031" + "00010203"
    assert p.ext_frame(0x6, 0xBD, b"\x20")[:-1].hex() == "e60100bd20"
    body = bytes.fromhex("43c8801000")
    assert p.raw_frame("43.C8.80.10.00") == body + bytes([sum(body) & 0xFF])
    assert p.decode_timecode(bytes([0x12, 0x34, 0x56, 0x01])) == "01:56:34:12"
    assert p.klv_request("StatusSPL", 1)[:16].hex() == "060e2b340205010a0e10010101031b00"  # v2.5 Table 37/38


def test_cpl_spl_roundtrip():
    cpl = "C043D024-08BB-45FB-A72B-83AABBB1828C"
    spl, xml = p.build_cpl_spl_xml(cpl, "Trailer <A&B>", 2811, (25, 1))
    assert spl == p.cpl_spl_uuid(cpl.lower()) == p.cpl_spl_uuid(cpl)
    items = p.parse_spl_xml(xml)
    assert len(items) == 1
    item = items[0]
    assert item["cpl_uuid"] == cpl.lower()
    assert item["title"] == "Trailer <A&B>"
    assert item["fps"] == 25 and item["duration"] == 112.44
    assert item["cues"] == []
    assert "AutomationCue" not in xml and "Lamp" not in xml


async def _scenario():
    st, s1, s2 = await fake_dcp.start("127.0.0.1", 15000, 15730)
    try:
        await _steps(st)
    finally:
        s1.close()
        s2.close()


async def _steps(st):
        c = DCP2000Client("127.0.0.1", 15000)
        info = await c.device_info()
        assert info.product == "DCP2000" and info.serial == "123456" and info.protocol_version == "1.05"
        assert await c.tcp_protocol_version() == "1.3"
        clips = await c.list_clips()
        assert clips == sorted(fake_dcp.CLIPS)
        # clip without KDM -> server ejects -> clear error
        try:
            await c.cue_clip(b"KDMLESS\x00", timeout=3)
        except DCPCommandError as err:
            assert "could not load" in str(err)
        else:
            raise AssertionError("expected load failure")
        assert (await c.status()).state == "ejected"
        assert await c.loaded_id() is None

        await c.cue_clip(b"TRAILER2", 240)
        assert await c.loaded_id() == b"TRAILER2"
        assert await c.current_frame() == 0  # firmware quirk, see fake_dcp
        assert await c.timecode() == "00:00:09:15"  # 240 frames @ 25 fps
        assert await c.measure_fps(3600) == 25
        assert st.frame == 240  # position restored
        await c.cue_clip(b"SPOT1\x00\x00\x00")
        assert await c.measure_fps(1440) == 24
        await c.cue_clip(b"TRAILER2", 240)
        assert await c.last_frame() == 3600
        assert await c.current_uuid() == "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        assert await c.uuid_for_id(b"FEATURE\x00") == "12345678-1234-1234-1234-123456789abc"
        assert await c.current_title() == "Trailer Herbst"
        assert await c.title_for_id(b"FEATURE\x00") == "Hauptfilm"
        assert await c.frames_for_id(b"FEATURE\x00") == 172800
        assert (await c.status()).state == "paused"  # real server: still after cue

        await c.play()
        assert (await c.status()).state == "playing"
        assert st.frame > 240 and await c.timecode() != "00:00:09:15"
        await c.pause()
        assert (await c.status()).state == "paused"
        assert await c.timecode() is not None
        await c.step_back()

        assert await c.gpi() == (0, 0b101)
        await c.set_gpo(0x81)
        assert st.gpo == 0x81
        await c.projector(p.PROJ_SHUTTER, 0)
        assert st.log[-1] == "43 c8 80 10 00 " + "%02x" % (sum(bytes.fromhex("43c8801000")) & 0xFF)

        try:
            await c.cue_clip(b"NOPE\x00\x00\x00\x00")
        except DCPCommandError:
            pass
        else:
            raise AssertionError("expected NAK")

        # reconnect after the server drops the socket
        await c._conn._writer.drain()
        c._conn._writer.close()
        assert (await c.status()).state in ("paused", "playing")
        await c.close()

        # KLV (v2.5)
        assert await probe_klv("127.0.0.1", 15730) == 0x05
        assert await probe_klv("127.0.0.1", 15999, timeout=0.5) is None
        k = KLVClient("127.0.0.1", 15730)
        assert await k.api_version() == "2.5.0"
        assert (await k.product_info()).serial == "123456"
        cpls = await k.get_cpl_list()
        assert len(cpls) == len(fake_dcp.CLIPS)
        info = await k.get_cpl("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
        assert info.title == "Trailer Herbst" and info.fps == 25 and info.kind == "feature"
        assert info.width == 2048 and info.channels == 6 and not info.encrypted
        spl = await k.status_spl()
        assert spl.spl_uuid.startswith("99999999") and spl.spl_percent == 21
        assert spl.remaining == 116 and spl.event_id.endswith("e2")
        assert spl.cpl_uuid is not None
        assert (await k.get_spl_list())[0] == spl.spl_uuid
        assert (await k.get_spl_info(spl.spl_uuid))["title"] == "Abendvorstellung"
        await k.simple("PlaySPL")  # answered after 4 s > default timeout 3 s
        assert st.klv_log.count("PlaySPL") == 1  # sent exactly once
        xml = await k.retrieve_spl(spl.spl_uuid)
        assert xml.startswith("<ShowPlaylist>") and xml.endswith("</ShowPlaylist>")
        items = p.parse_spl_xml(xml)
        assert [i["kind"] for i in items] == ["pattern", "composition"]
        assert items[1]["start"] == 2.0 and items[1]["duration"] == 144.0
        assert items[1]["cues"] == ["Licht_aus"] and p.format_hms(3725) == "01:02:05"
        await k.simple("PauseSPL")
        await k.skip_to_event("00000000-0000-0000-0000-0000000000e2")
        await k.jump_to_timecode("00:01:30.12")
        assert st.klv_tc == "00:01:30.12"
        await k.jump(-180)
        await k.loop_mode(1)
        try:
            await k.load_spl_uuid("00000000-0000-0000-0000-000000000001")
        except DCPCommandError as err:
            assert "failed" in str(err)
        else:
            raise AssertionError("expected RRP failed")
        await k.close()
        # draft-style key (byte 6 = 0x04) is rejected like the real server does
        assert await probe_klv("127.0.0.1", 15730) == 0x05


def _ev(kind, frames, rate, cues=()):
    tag = "Composition" if kind == "c" else "Pattern"
    dur = "IntrinsicDuration" if kind == "c" else "Duration"
    cue_xml = "".join(
        f'<AutomationCue><Action>{a}</Action><Offset Kind="{k}">{n}</Offset></AutomationCue>'
        for a, k, n in cues
    )
    return (f"<Event><Id>urn:uuid:{len(cue_xml):08d}</Id><ElementList><MainElement><{tag}>"
            f"<AnnotationText>{kind}{frames}</AnnotationText><{dur}>{frames}</{dur}>"
            f"<EditRate>{rate} 1</EditRate></{tag}></MainElement>{cue_xml}</ElementList></Event>")


def test_credits():
    spl = "<ShowPlaylist><PackList><Pack><EventList>" + "".join([
        _ev("p", 960, 24, [("Licht Dia", "End", 216)]),           # pre-show: pattern, ignored
        _ev("c", 2640, 24, [("Licht Dia", "End", 0)]),            # trailer < 15 min, ignored
        _ev("c", 157300, 25, [("Licht Dia", "Start", 147775)]),  # NoGoodMen: 6:21 before end
        _ev("c", 36000, 24, [("Licht Dia", "Start", 24)]),       # cue 24:59 before end, ignored
        _ev("c", 43200, 24, [("Licht Dia", "End", 2400), ("Media", "End", 1200),
                             ("Licht Dia", "End", 4800)]),       # double feature: latest Dia
        _ev("p", 288, 24, [("Licht Einlass", "Start", 0)]),
    ]) + "</EventList></Pack></PackList></ShowPlaylist>"
    items = p.parse_spl_xml(spl)
    assert items[0]["cue_times"] == [{"action": "Licht Dia", "at": 31.0}]
    assert items[2]["cues"] == ["Licht Dia"] and items[2]["cue_times"][0]["at"] == 5911.0
    credits = p.find_credits(items)
    assert len(credits) == 2
    feature = items[2]
    assert credits[0]["position"] == feature["start"] + 5911.0
    assert credits[0]["end"] - credits[0]["position"] == 381.0
    last = items[4]
    assert credits[1]["position"] == last["start"] + 1800 - 100.0
    assert p.find_credits(p.parse_spl_xml(p.build_cpl_spl_xml(
        "C043D024-08BB-45FB-A72B-83AABBB1828C", "x", 200000, (24, 1))[1])) == []


def test_scenario():
    asyncio.run(_scenario())


if __name__ == "__main__":
    test_frames_match_docs()
    test_cpl_spl_roundtrip()
    test_credits()
    test_scenario()
    print("all tests passed")
