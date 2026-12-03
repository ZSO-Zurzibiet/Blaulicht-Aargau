# Blaulicht Monitor Aargau

Web-Dashboard (Flask + SQLite) für öffentlich publizierte Ereignis- und Medienmeldungen.

## Lokal starten
1. Python 3.10+ installieren.
2. Im Projektordner: `python -m venv .venv`
3. Aktivieren (Windows): `.venv\Scripts\activate`
4. `pip install -r requirements.txt`
5. `python app.py`
6. Browser öffnen: `http://localhost:5000`

Der Scanner startet beim Programmstart und prüft danach alle 15 Minuten. Der Button «Jetzt aktualisieren» löst einen manuellen Lauf aus.

## Deployment
Das Projekt enthält ein Dockerfile. Auf einem dauerhaft laufenden VPS/Container hosten und eine HTTPS-Domain davor schalten. Persistentes Volume für `blaulicht.db` einrichten, damit das Archiv Neustarts überlebt. Nicht auf einem kurzlebigen Serverless-Dienst ohne dauerhaften Scheduler/Datenspeicher betreiben.

## Wichtige Einschränkungen vor Produktivbetrieb
- Die KAPO-Aargau-Medienseite ist offiziell, rendert Teile der Suche jedoch clientseitig. Die generische HTML-Erkennung kann dort je nach Seitenänderung keine Einträge finden. Für zuverlässigen Betrieb muss die offizielle Suchschnittstelle bzw. ein RSS-/JSON-Feed geprüft und integriert werden.
- `polizei-aargau.ch` ist eine ergänzende Drittquelle, keine Behörde. Sie ist entsprechend markiert und darf nicht als amtliche Bestätigung verstanden werden.
- Die HTML-Erkennung ist bewusst generisch und kann Navigationslinks oder unvollständige Snippets liefern. Auch Gemeindezuordnung und Ereignisklassifizierung erfolgen regelbasiert und können falsch oder leer sein. Vor echtem Dauerbetrieb sind Quellenadapter, Tests und ein Monitoring der Parserfehler nötig.
- Es werden keine Einsatzdaten in Echtzeit gesammelt. Nur öffentlich publizierte Meldungen.
- Vor dem Crawling Nutzungsbedingungen, robots.txt, Abruflimits und Urheber-/Datenbankrechte der jeweiligen Quellen prüfen. Keine Volltexte oder Bilder kopieren; nur kurze Vorschau und Link speichern.
- Keine Verfügbarkeitsgarantie. Eine fehlende Meldung bedeutet nicht, dass kein Ereignis stattgefunden hat.
- Der Beispiel-User-Agent enthält eine Platzhalter-Kontaktadresse; vor Betrieb durch eine echte Kontaktadresse ersetzen.

## Funktionen (Version 2)
- Filter nach Stichwort, Ereignisart, Bezirk, Gemeinde und Datum
- Zuordnung der 196 Gemeinden zu den 11 Bezirken gemäss Aargauer Dekret (Stand 1.1.2026)
- Interaktive Karte mit Gemeinde-Markierungen (Gemeindezentrum, nicht exakter Ereignisort)
- Automatisch erzeugte Kurzvorschau aus dem gefundenen Quellenausschnitt (keine KI-Faktenprüfung)
- Zusammenfassung gleicher normalisierter Titel-/Orts-/Kategorie-Schlüssel in der Anzeige; unterschiedliche Ereignisse werden nicht automatisch als identisch behauptet
- Filter nach Stichwort, Ereignisart und Erfassungsdatum
- Tageskennzahlen
- Archiv bis maximal 500 Treffer pro Ansicht
- Quellen-/Scanprotokoll
- Duplikat-Erkennung anhand Titel + URL
- Quellenstatus: amtlich vs. ergänzend
- Geokoordinaten werden bei Bedarf über den öffentlichen Photon-Geocoder ermittelt und lokal zwischengespeichert; Internetzugriff nötig
