# AL15 Flow Studio

Erste Version (1.0). Prozessdaten über die Node-RED-Palette **node-red-contrib-al15** (im Programm enthalten, wird automatisch geprüft und installiert). **Weiterentwickeln (auch mit einer KI):** Handbuchkapitel „Weiterentwickeln: Übergabe an Entwickler oder KI“ (im Programm F1, im Quelltext `V3_HB_DE`, id `handover`).

Erzeugt fertige Node-RED-Flows für den ifm IO-Link-Master **AL1590 / AL1591** (IoT-Core) – ohne Kenntnisse in Node-RED, REST oder JSON. Das Studio liest die Datenstruktur des Masters (`gettree`), du wählst Werte, Funktionen und Dashboard-Seiten aus, und es erzeugt die Flows oder überträgt sie direkt in Node-RED auf dem AL15. Oberfläche und Handbuch auf Deutsch und Englisch.

Nachfolger des [AL15 Flow Builder](https://github.com/AutomationFrank/al15-flow-builder).

*English version below.*

> **Disclaimer**
> Diese Software ist kein offizielles ifm-Produkt. Das AL15 Flow Studio wird ausschließlich zu Demonstrations- und Evaluierungszwecken bereitgestellt. Es wurde als internes Werkzeug / Prototyp entwickelt, um Konfigurationsabläufe zu vereinfachen und mögliche Ansätze für die Geräteeinrichtung zu zeigen.
> Diese Software wird von ifm weder freigegeben noch unterstützt oder gepflegt. Sie ist nicht nach offiziellen Produkt-, Qualitäts- oder Sicherheitsstandards getestet. Die Anwendung ist nicht digital signiert; Betriebssystem oder Virenschutz können daher beim Start eine Warnung anzeigen. Die Nutzung erfolgt vollständig auf eigenes Risiko.

![Werteliste](docs/werteliste.png)

## Download und Start (Windows)

1. Unter [Releases](../../releases) die aktuelle `AL15-Flow-Studio-v<Version>.zip` herunterladen und entpacken.
2. `AL15FlowStudio_<Version>.exe` doppelklicken – keine Installation, kein Python nötig.
3. Handbuch: PDF in der ZIP (Deutsch und Englisch) oder im Programm mit **F1**.

Einstellungen und IODD-Cache liegen in `%APPDATA%\AL15FlowStudio`.

## Funktionen

- **Wizard** – Schritt für Schritt: Verbinden → Ziele → Werte → Funktionen → Dashboard → Aufzeichnung → moneo → OPC UA → Übertragen (nur die Schritte, die zu deinen Zielen gehören)
- **Prozessdaten** lesen und schreiben (pdin/pdout), IODD-interpretiert in physikalischen Einheiten, gebündelt nach Takt
- **Parameter** lesen/schreiben, Parametersatz sichern, vergleichen und zurückschreiben
- **IODDs** automatisch über den IODDfinder holen und auf den AL15 übertragen
- **Digital I/O** (Pin 2 / Pin 4) und **Watchdog** für Master und Ports
- **Berechnungen** (Analogwandler, ComputeBox) und **Logik** (LogicBox, Hysterese, Flanke, Stufenschalter, In to Out mit OR / AND / XOR und Klammern oder skaliertem Zahlenwert)
- **Dashboards ohne Programmieren** (FlowFuse Dashboard 2.0): Seiten per Drag & Drop mit Einfügemarkierung, Live-Vorschau jedes Elements und der ganzen Seite
  - Anzeigen: Kachel, Kachel mit Chart, Mehrfach-Chart, Rundinstrument, Balken, LED / Ampel, Statustext, Tabelle, Statistik
  - Bedienen: Schalter, Taster, Eingabe, Auswahl, Schieber – über die vorhandenen Schreibwege mit Rückmeldung
- **Aufzeichnung** als CSV per FTP/FTPS/SFTP, Anbindung an **moneo** (IoT-Core-Agent) und **OPC-UA-Server**
- **Prozessdaten über node-red-contrib-al15**: Raten R1–R4 mit Totband je Wert, AL15 in meldet nur Änderungen, Snapshot über AL15 get, pdout schreiben über AL15 out mit Rücklesen – alle Werte im Datenmodell `global.AL15`
- **Palette automatisch**: „Verbindung prüfen“ zeigt Version und Zustand, „Übertragen“ installiert oder aktualisiert sie und startet Node-RED bei Bedarf über den IoT-Core neu
- **Auf AL15 übertragen** (Node-RED Admin API, vorher Sicherung), danach Editor und Dashboard über den Hostnamen im Browser öffnen

![Wizard, Schritt Dashboard](docs/wizard-dashboard.png)

## Voraussetzungen

- ifm AL1590 / AL1591 mit IoT-Core, vom PC aus erreichbar
- Node-RED auf dem AL15 (geprüft mit Node-RED 4 und 5; ab Werk aus – das Studio kann es starten)
- Für Dashboards: `@flowfuse/node-red-dashboard` in Node-RED
- `node-red-contrib-al15` ab 0.6.0 – installiert das Studio selbst

## Aus dem Quellcode starten

Python 3.8 oder neuer mit tkinter (unter Windows im Python-Installer enthalten). Es werden keine weiteren Pakete benötigt.

```
start_local.bat
```

oder direkt `python AL15FlowStudio_<Version>.py`. Flows ohne Oberfläche aus einer gespeicherten kompletten Konfiguration:

```
python AL15FlowStudio_<Version>.py --build projekt.json --out flows.json [--host 192.168.0.10]
```

## Selbsttest

```
run_tests.bat
```

bzw. `python AL15FlowStudio_<Version>.py --selftest` – über 100 Stufen, ohne Gerät und ohne Oberfläche. Einige Stufen führen das erzeugte JavaScript mit Node.js aus, wenn `node` installiert ist.

## EXE und Release bauen

```
build_release.bat
```

Installiert PyInstaller (`requirements-build.txt`), erzeugt die Handbücher als PDF (über Edge oder Chrome), baut die EXE und packt `dist\AL15-Flow-Studio-v<Version>.zip` (EXE, Handbuch DE/EN, LIESMICH.txt). Die ZIP gehört als Asset in ein GitHub-Release.

## Aufbau

| Datei / Ordner | Inhalt |
|---|---|
| `AL15FlowStudio_<Version>.py` | das komplette Programm (eine Datei, nur Python-Standardbibliothek) |
| `start_local.bat`, `run_tests.bat`, `build_release.bat` | Start, Selbsttest, Release bauen |
| `tools/make_release.py` | Handbuch-PDFs, EXE und ZIP erzeugen |
| `tools/test_palette_runtime.js` | erzeugte Flows mit der echten Palette gegen einen Mock-Master laufen lassen |
| `tools/geraetetest.py` | Test am echten AL15 (Werte, Logik, Seiten) |
| `tools/fix_bundle.py` | Offline-Paletten für den AL15 umbauen |
| `tools/testprojekt/` | Beispielprojekt (Dashboard und Logik) |
| `paletten/` | Offline-Paletten für den AL15 (Dashboard 2.0, OPC UA, MQTT-Broker, node-red-contrib-al15) mit Prüfsumme und Lizenz, siehe `paletten/LIESMICH.md` |
| `release/LIESMICH.txt` | Vorlage für die Kurzanleitung in der ZIP |
| `docs/` | Bilder für dieses README |

## Lizenz

Apache License 2.0 – siehe [LICENSE](LICENSE) und [NOTICE](NOTICE).

---

## English

AL15 Flow Studio 1.0 (first version; process data via the Node-RED palette node-red-contrib-al15, contained in the program and installed automatically) generates ready-to-use Node-RED flows for the ifm IO-Link master **AL1590 / AL1591** (IoT core) – no knowledge of Node-RED, REST or JSON needed. It reads the master's data structure (`gettree`); you choose values, functions and dashboard pages, and it generates the flows or transfers them straight into Node-RED on the AL15. User interface and manual in German and English. Successor of the [AL15 Flow Builder](https://github.com/AutomationFrank/al15-flow-builder).

> **Disclaimer**
> This software is not an official ifm product. The AL15 Flow Studio is provided for demonstration and evaluation purposes only. It has been developed as an internal/prototype tool to simplify configuration workflows and showcase possible approaches for device setup.
> This software is not released, supported, or maintained by ifm. It is not tested according to official product quality or security standards. The application is not digitally signed, which means your operating system or antivirus software may display a warning when starting it. Use of this tool is entirely at your own risk.

**Download and start (Windows):** download `AL15-Flow-Studio-v<version>.zip` from [Releases](../../releases), unzip, double-click `AL15FlowStudio_<version>.exe` – no installation, no Python needed. Manual as PDF in the ZIP or **F1** in the program. Settings and IODD cache are stored in `%APPDATA%\AL15FlowStudio`.

**Features:** wizard; read/write process data (IODD-interpreted, rates R1–R4 with deadband); parameters, parameter sets; IODD download and transfer to the AL15; digital I/O and watchdog; calculations and logic (incl. In to Out with OR / AND / XOR and brackets or scaled numbers); dashboards without programming (FlowFuse Dashboard 2.0) with drag & drop and live preview – tile, chart, multi chart, gauge, bar, LED, status text, table, statistics, switch, push button, input, selection, slider; CSV recording via FTP/FTPS/SFTP, moneo and OPC UA server; process data via node-red-contrib-al15; palette check and automatic install; transfer to the AL15 and open editor and dashboard via the host name.

**Requirements:** AL1590 / AL1591 with IoT core reachable from the PC; Node-RED on the AL15 (tested with 4 and 5); for dashboards `@flowfuse/node-red-dashboard`.

**From source:** Python 3.8+ with tkinter, no other packages – `start_local.bat` or `python AL15FlowStudio_<version>.py`. Self-test: `run_tests.bat`. Release: `build_release.bat`.

**License:** Apache License 2.0 – see [LICENSE](LICENSE) and [NOTICE](NOTICE).
