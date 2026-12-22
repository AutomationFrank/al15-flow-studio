# Offline-Paletten für das Release

`tools/make_release.py` legt alle `*.tgz` aus diesem Ordner (mit `.sha256` und der Lizenz des Pakets)
in den Ordner `Paletten/` des Release-ZIP. Das Studio findet sie dort neben der EXE und installiert
sie bei „Auf AL15 übertragen“, wenn sie in Node-RED auf dem AL15 fehlen.

Die tgz-Dateien liegen mit Prüfsumme (`.sha256`) und Lizenztext (`<Name>-LICENSE.txt`) hier im Repository –
zum Bauen aus dem Quellcode und für eine Installation von Hand über den Paletten-Manager von Node-RED. Es sind Offline-Bundles
(npm pack mit allen Abhängigkeiten, Node-RED 4.1 / Node.js 22 / ARM64), z. B.:

- `flowfuse-node-red-dashboard-1.34.0-al15.1.1.tgz` + `.sha256` – @flowfuse/node-red-dashboard (Apache-2.0), 27 Node-Typen
- `node-red-contrib-opcua-0.2.355-al15.2.1.tgz` + `.sha256` – node-red-contrib-opcua (Apache-2.0 laut LICENSE), 9 Node-Typen
- `node-red-contrib-aedes-1.4.0.tgz` + `.sha256` – node-red-contrib-aedes, MQTT-Broker (MIT); das Studio erzeugt dafür keine Nodes

Die Pakete mit „-al15.x.y“ enthalten die Laufzeit als `payload.tar.gz`; `install.js` entpackt sie beim Installieren nach
`runtime/`. Die Vorgänger (1.34.0-al15.1, 0.2.355-al15.2, nicht mehr enthalten) entpackten in den Paketordner – npm löscht die Module
dort bei der nächsten Installation. Umbauen: `python tools/fix_bundle.py <tgz> <Zielordner> <neue Version>`.
Je Palette nur eine Version in diesem Ordner. Ältere löschen.

Bekannt sind die Pakete aus `V24_PALS` im Programm (Dashboard 2.0, OPC UA, MQTT-Broker aedes); andere bricht das Skript ab.
Neue Pakete auch in `NOTICE` eintragen.

## node-red-contrib-al15 (3.0)

Die Palette **node-red-contrib-al15** steckt im Programm selbst (eingebettet, mit Prüfsumme) – „Auf AL15
übertragen“ installiert oder aktualisiert sie ohne Datei. Liegt hier zusätzlich
`node-red-contrib-al15-<Version>.tgz` (MIT), kommt sie mit `.sha256` und Lizenz in `Paletten/` des ZIP –
für eine Installation von Hand über den Paletten-Manager.
