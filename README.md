# Doremi DCP-2000 für Home Assistant

Custom Integration zur Steuerung von Doremi DCP-2000 Kinoservern über das
Netzwerk – Einrichtung komplett über die Oberfläche, beliebig viele Server pro
Home-Assistant-Instanz.

## Installation

### Über HACS (empfohlen bei mehreren HA-Instanzen)

1. In jeder HA-Instanz: **HACS → ⋮ → Benutzerdefinierte Repositories** →
   `https://github.com/Haraldbbag/ha_dcp2000`, Typ *Integration* →
   herunterladen → HA neu starten.
2. Updates verteilt ihr danach zentral: `version` im Manifest erhöhen, Release
   taggen, HACS bietet das Update in allen Instanzen an.

### Manuell

Ordner `custom_components/doremi_dcp2000` nach `/config/custom_components/`
kopieren und HA neu starten.

## Einrichtung

**Einstellungen → Geräte & Dienste → Integration hinzufügen → Doremi DCP-2000**

| Feld | Bedeutung |
|------|-----------|
| Host | IP-Adresse des Servers |
| Port | Steuerport, Standard **5000** |
| Name | z. B. „Kino 1“ – wird Gerätename und Präfix der Entitäten |

Pro Saal einfach erneut hinzufügen. Der Server wird über seine Seriennummer
erkannt; doppelte Einrichtung wird abgelehnt. IP-Wechsel: **⋮ → Neu konfigurieren**.

### Optionen (⋮ → Optionen)

| Option | Standard | Wirkung |
|--------|----------|---------|
| Abfrageintervall | 2 s | Polling von Status, Frame, Clip |
| Standard-Bildrate | 24 | Umrechnung Frames ↔ Sekunden, solange KLV aus ist |
| GPIO-Entitäten | aus | 8 GPI-Binärsensoren + 8 GPO-Schalter + GPI-Byte |
| CPL/SPL-API (KLV) | aus | SPL-Steuerung, CPL-Titel in der Quellenliste, echte Bildrate |
| KLV-Port | 11730 | Wird beim Speichern getestet |
| Spielplan lesen (Scheduler) | aus (neu eingerichtet: an) | Spielplan über die SOAP-Web-Services, siehe unten |
| Port / Benutzer / Passwort Web-Services | 10000 / manager / password | Wird beim Speichern getestet (Login + GetSchedulerStatus) |
| Abfrageintervall Spielplan | 5 Min. | Abfrage des Schedulers |
| Tage im Voraus | 14 | Zeitraum der Abfrage |
| Gelaufene Vorstellungen behalten | 183 Tage | Verlauf in `.storage` |
| Spieltag beginnt um | 4 Uhr | Spätvorstellungen nach Mitternacht zählen zum Vortag |
| Pause gilt als Ende nach | 180 Min. | Notbremse für eine vergessene Playlist |
| Externe Player | – | Optional, geordnete Liste, erster spielender gilt |

## Entitäten

- **Media Player** – Play / Pause / Stop / Spulen (Frame-genau), Quellenliste =
  alle Clips auf dem Server (Quelle wählen = Clip laden). Mit KLV zusätzlich
  „Nächster/Vorheriger Titel“ = nächstes/vorheriges CPL der SPL.
- **Sensoren** – Transport (Wiedergabe/Pause/Geladen/Gestoppt), Titel, Clip-ID,
  CPL-UUID, Timecode, Fortschritt %, **Restzeit Clip** (hh:mm:ss, Attribut
  `seconds`), Anzahl Clips; mit KLV: SPL-Status, SPL-Fortschritt, SPL-UUID,
  **Restzeit SPL** (hh:mm:ss) und **SPL aktuelles Event** – Zustand ist der Titel
  des laufenden Events, das Attribut `items` enthält die komplette Event-Liste
  der geladenen SPL (Titel, Typ, Start, Dauer, Bildrate, Automation-Cues,
  `current`) für Dashboards.
- **Buttons** – Dowser öffnen/schließen, Projektor an/aus (generische
  Projektorbefehle `43.C8.80…` über den Server), Frame zurück, Bibliothek
  aktualisieren; mit KLV: SPL abspielen/pausieren/auswerfen.
- **Auswahl „Show-Playlist“** (mit KLV-API) – alle auf dem Server gespeicherten
  SPLs mit Namen, alphabetisch. Auswahl lädt die SPL (Bild bleibt schwarz bis
  Play); zeigt die aktuell geladene SPL an.
- **Binärsensoren** – Verbunden; GPI 1–8 (Option).
- **Schalter** – GPO 1–8 (Option). Der Server meldet Ausgänge nicht zurück,
  daher „angenommener Zustand“, der letzte Wert wird nach Neustart wiederhergestellt.

## Dashboard-Karte

Die Integration bringt eine eigene Karte mit und trägt sie selbst als
Dashboard-Ressource ein (bei Ressourcen im YAML-Modus bitte
`/doremi_dcp2000/doremi-dcp2000-card.js` als Modul eintragen).

```yaml
type: custom:doremi-dcp2000-card
entity: media_player.kino_1
show_playlist: true        # Event-Liste rechts (Standard: an)
show_frame_buttons: false  # Knöpfe „Frame zurück/vor“ (Standard: aus)
show_seek_buttons: false   # Knöpfe „−N s / +N s“ (Standard: aus)
seek_seconds: 10           # Sprungweite der Sekunden-Knöpfe
show_credits: true         # „Hauptfilm in“ / „Abspann in mm:ss“ unter dem SPL-Balken (Standard: an)
```

- Oben der aktuelle Clip (bzw. das aktuelle SPL-Element), darunter die ganze
  SPL: links Timecode / Länge, rechts Restzeit, Balken mit Prozent.
- Unter dem SPL-Balken vor dem Hauptfilm „Hauptfilm in mm:ss“, sobald er läuft
  „Abspann in mm:ss“ (beides ab 1 Std. h:mm:ss), danach „Abspann läuft“
  bis zum Ende des Hauptfilms. Hauptfilm = Composition länger als 15 Min.; Abspann = Cue
  mit „Dia“ im Namen (z. B. „Licht Dia“) höchstens 15 Min. vor Clipende (bei mehreren der
  späteste). Die Startpunkte stehen im Attribut `credits` des Mediaplayers
  (`position`/`end` in Sekunden ab SPL-Anfang). Ohne passenden Cue bleibt die Zeile leer.
- Rechts die Events der geladenen SPL mit Automation-Cues; das laufende ist markiert.
- Knöpfe: zurück (zum Anfang des Clips; in den ersten 3 s: vorheriger Clip),
  optional −N s und Frame zurück, Play/Pause, optional Frame vor und +N s,
  nächster Clip, Auswerfen. Links unten steht der Transportmodus.
- **Auswerfen:** bei Wiedergabe mit Sicherheitsabfrage; bei Pause sofort;
  sonst öffnet sich der Ladedialog (Reiter CPL / SPL, Suche). Bei einer SPL
  werden vor dem Laden ihre Automation-Cues angezeigt. „Abspielen“ startet
  sofort, „Pause“ lädt und bleibt auf dem ersten Frame stehen. Eine SPL kann
  der DCP-2000 nicht ohne Start pausieren: Für „Pause“ schickt die Integration
  ein einzelnes `PlaySPL`, der Server macht seine Prüfungen (ca. 30–60 s,
  Anzeige „Startet …“) und parkt die Show pausiert am Anfang.
- **Springen:** Klick auf ein Event, Clip-Balken ziehen, Klick auf den
  Timecode (Eingabe HH:MM:SS:FF), vor/zurück, Frame- und Sekunden-Knöpfe.

### Transportmodus

Pro Server gibt es die Auswahl **Transportmodus** (`select.<name>_transportmodus`),
umschaltbar in der Geräteseite oder per Skript (`select.select_option`); der
Media Player zeigt ihn im Attribut `transport_mode`. Der Modus gilt in der
Integration selbst, also auch für Skripte und Automationen.

| Modus | Sprünge während der Wiedergabe |
|-------|-------------------------------|
| **Cinema** (Standard) | gesperrt – erst pausieren, wie am Doremi selbst |
| **Mediaplayer** (QC-Sichtungen) | erlaubt: die Integration pausiert, springt und spielt weiter; Frame-Schritte bleiben in Pause |

Nach jedem Befehl fragt die Integration 8 s lang alle 0,5 s den Status ab,
damit die Anzeige sofort folgt.

## Aktionen (Dienste)

Alle Aktionen zielen auf den Media Player des jeweiligen Servers:

```yaml
# Clip laden und ab Frame 0 starten
action: doremi_dcp2000.cue_clip
target:
  entity_id: media_player.kino_1
data:
  clip: "SPOT1"        # Clip-ID, Eintrag aus der Quellenliste oder CPL-Titel
  autoplay: true

# Nächsten Clip nahtlos anhängen (Preview-Preset)
action: doremi_dcp2000.queue_clip
target: {entity_id: media_player.kino_1}
data: {clip: "TRAILER2"}

# Projektor-Kanal umschalten
action: doremi_dcp2000.projector_channel
target: {entity_id: media_player.kino_1}
data: {channel: 3}

# Beliebigen Sony-9-Pin-Befehl senden (Prüfsumme wird ergänzt), Antwort zurück
action: doremi_dcp2000.send_command
target: {entity_id: media_player.kino_1}
data: {command: "61 20 0A"}
response_variable: antwort

# Inhalte auflisten (Clips; mit KLV auch CPLs, SPLs, KDMs)
action: doremi_dcp2000.list_content
target: {entity_id: media_player.kino_1}
response_variable: inhalte
```

Für die Karte und Automationen: `load_content` (CPL/SPL laden, `start: play|pause`),
`seek` (Timecode, Position oder relativer `offset` in Sekunden; bei SPL per
`JumpToTimeCode`), `step_frames` (±N Frames), `skip_to_event`,
`eject`, `get_library` (alle CPLs/SPLs mit Titeln).

Weitere: `set_frame`, `step_back`, `set_gpo` (ganzes Byte), sowie mit KLV
`spl_load` (gespeicherte SPL per Name/UUID laden, oder XML laden/speichern), `spl_command`
(play/pause/eject/skip/loop), `spl_jump`, `spl_retrieve`.

Beispiel-Automation: Dowser schließen, wenn der Film zu Ende ist

```yaml
triggers:
  - trigger: state
    entity_id: sensor.kino_1_transport
    from: playing
    to: stopped
actions:
  - action: button.press
    target: {entity_id: button.kino_1_dowser_schliessen}
```

## Bildrate, Position und Startverzögerung

- **Position/Fortschritt** werden aus dem Timecode berechnet, weil `60.A2`
  (aktueller Frame) auf der DCP-2000-Firmware immer 0 liefert.
- **Bildrate je Clip** (24, 25, 30, 48 … fps): Ohne KLV-API gibt es keinen
  Lesebefehl dafür. Die Integration misst sie deshalb, indem sie im Pause-Zustand
  kurz auf einen Testframe springt, den Timecode liest und zurückspringt.
  Das passiert automatisch nach jedem Laden über HA (`cue_clip`, Quelle
  wählen) und per Button **Bildrate messen**. Clips, die anders geladen wurden,
  starten mit der Standard-Bildrate und werden korrigiert, sobald der Timecode
  einen höheren Frame-Wert zeigt. Ergebnisse werden je Clip gespeichert
  (überleben Neustarts).
- **Titel und Länge aller Clips** liest die Integration beim Einlesen der
  Bibliothek mit denselben Befehlen, die Doremis eigenes Tool benutzt
  (`E6.09.00.BE.10 <ID>` und `69.BB.02 <ID>`). Die Quellenliste zeigt
  „Titel (Clip-ID)“, alphabetisch sortiert. Die Clip-ID entspricht den ersten
  8 Zeichen der CPL-UUID.
- **Startverzögerung:** Der Server prüft vor dem Abspielen u. a. KDM und
  Projektor-Verbindung, das kann bis ~30 s dauern. Nach „Play“ aus HA zeigt der
  Player daher „Startet …“ (Transport-Sensor `starting`), bis der Film läuft.
  Laden wartet bis zu 60 s; lässt sich ein Clip nicht laden (Server wirft aus,
  z. B. fehlender/abgelaufener KDM), meldet die Aktion einen Fehler und der
  Transport zeigt „Ausgeworfen“.

**Show-Playlists:** SPLs können Automation-Cues enthalten (z. B. Licht,
Projektorlampe, Format). Diese werden beim Abspielen ausgeführt – auch wenn
über Home Assistant gestartet. Mit `spl_retrieve` lässt sich das XML vorher
prüfen. Der erste `PlaySPL` nach dem Laden wird beim DCP-2000 sofort bestätigt; dann
laufen die Sicherheitsprüfungen (ca. 30–60 s, Status bleibt „stopped“) und der
Server parkt die Show in Pause am Anfang. Die Integration erkennt das und
schickt automatisch ein zweites `PlaySPL` (gilt für Media-Player-Play, Button
und `spl_command`). Bis die Show läuft, zeigt sie „Startet …“ (max. 90 s). Befehle werden nach einem Timeout nie automatisch wiederholt.

## Protokoll-Hinweise

Grundlage sind die Doremi-Dokumente *DCP-2000 API Description* v1.0/v1.5 und
*CPL & SPL API Description* (Entwurf 2006).

- **Steuerung (Port 5000):** Sony-9-Pin-Befehle in einem 12-Byte-TCP-Header
  (`s9p `). Eine persistente Verbindung, Befehle werden serialisiert, bei
  Verbindungsabbruch wird automatisch neu verbunden.
- **Clip laden:** wie im Dokument empfohlen per Auto-Modus
  (`40.41` → `48.14 <ID>` → `40.15`), nicht per veraltetem `24.31`.
- **KLV-API („DCP-2000 Messages“, Doremi-Dokument CSL.TD.000109.DRM v2.5)** auf
  TCP **11730**: Nachrichtencodes und Felder nach v2.5 (der Entwurf von 2006
  verwendet andere Codes, darauf legt der Server einfach auf). Wird beim
  Einrichten automatisch erkannt und aktiviert; liefert über `GetCPLInfo` die
  exakte Bildrate jedes CPL, dazu Typ, Auflösung, Verschlüsselung, sowie
  SPL-Steuerung und -Status.
- Doremis Verwaltungstool spricht dasselbe Sony-9-Pin-Protokoll über
  **UDP 32896** (10-Byte-Vorspann `00 01 <Länge 16 bit> 00×6`); die Befehle
  funktionieren identisch über TCP 5000.
- `JumpForward/Backward` ignorieren laut Doku die Zeitangabe (fest 3 min) und
  funktionieren nur in Pause.

Debug-Log aktivieren:

```yaml
logger:
  logs:
    custom_components.doremi_dcp2000: debug
```

## Spielplan (Scheduler, ab 0.10.0)

Liest den Scheduler des Servers über die Doremi-SOAP-Web-Services
(`http://<server>:10000/dc/dcp/ws/v1/…`). **Nur lesend:** erlaubt sind nur
`Login`, `Logout`, `WhoAmI`, `GetScheduleList`, `GetScheduleInfo`,
`GetSchedulerStatus`, `GetSPLListInfo` und `GetSPLInfo`. Alle anderen Aufrufe
(Vorstellungen anlegen/löschen, Scheduler starten/stoppen, ShowControl,
Projektor) weist der Client ab, bevor etwas gesendet wird.

Zusätzlich verfolgt die Integration über den KLV-Status, was wirklich läuft:

- Start auf Play: passt eine geplante Vorstellung mit derselben SPL (±15 Min.),
  wird sie als laufend markiert; sonst entsteht ein Termin „Handstart: Titel“.
- Voraussichtliches Ende = jetzt + Restlaufzeit der SPL, laufend nachgeführt,
  auch während einer Pause. Steht der Server auf Pause und spielt ein
  externer Player der Liste, wird dessen Restzeit addiert.
- Ende bei Stop oder Eject (echte Zeit; deutlich vor dem erwarteten Ende =
  „abgebrochen“). Eine Pause länger als das Pausen-Zeitlimit beendet die
  Vorstellung ebenfalls: im Kalender am Beginn der Pause, in den Sensoren zum
  Zeitpunkt des Zeitlimits (damit Zeit-Trigger noch auslösen), Attribut
  `quelle` = `pause_zeitlimit`.

| Entität | Inhalt |
|---|---|
| `calendar.<gerät>_spielplan` | geplante und gelaufene Vorstellungen (Verlauf über die eingestellte Zeit) |
| `sensor.<gerät>_beginn_erste_vorstellung` | Beginn der ersten Vorstellung des Spieltags |
| `sensor.<gerät>_ende_letzte_vorstellung` | Ende der letzten Vorstellung des Spieltags (geplant → voraussichtlich → tatsächlich) |
| `sensor.<gerät>_beginn_nachste_vorstellung` | Beginn der nächsten noch nicht gestarteten Vorstellung |
| `sensor.<gerät>_ende_laufende_vorstellung` | voraussichtliches Ende der laufenden Vorstellung |
| `sensor.<gerät>_vorstellungen_heute` | Anzahl, Attribut `liste` (nur der Spieltag) |
| `sensor.<gerät>_letzte_vorstellung_status` | Erfolgreich / Fehlgeschlagen / Abgebrochen |
| `binary_sensor.<gerät>_scheduler` | Scheduler läuft |

Die Zeit-Sensoren haben das Attribut `quelle` (`geplant`, `voraussichtlich`,
`tatsaechlich`, `pause_zeitlimit`) und Titel, Beginn, Ende, Schedule-ID.
Die Integration arbeitet nur auf Serverebene; Werte für ein ganzes Haus als
Template-Sensor bilden. Die Aktion `doremi_dcp2000.get_schedule` (Ziel: der
Kalender) liefert die Rohdaten des Servers zum Prüfen.

Fehler: Server nicht erreichbar → die letzten Daten bleiben für 3 Abfragen,
dann „nicht verfügbar“ (die Kalender- und Zeit-Sensoren aus der Verfolgung
bleiben). Login abgelehnt → keine weiteren Versuche, HA fragt Benutzer und
Passwort neu ab.

## Testen ohne Server

`tests/fake_dcp.py` simuliert einen DCP-2000 (Port 5000 + KLV 11730):

```bash
python3 tests/fake_dcp.py 0.0.0.0     # dann in HA die IP dieses Rechners eintragen
python3 tests/test_client.py          # Protokoll-Tests
python3 tests/fake_soap.py 0.0.0.0    # Web-Services/Scheduler (Port 10000, braucht aiohttp)
python3 tests/test_schedule.py        # Spielplan-Tests (braucht aiohttp)
```
