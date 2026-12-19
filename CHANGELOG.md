# Änderungsprotokoll · Changelog

Alle wichtigen Änderungen an Metope stehen hier, die neueste Version oben. Das Format folgt [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), die Versionsnummern sind fortlaufend (0.x bedeutet Beta). Die Notizen sind in einfacher Sprache auf Deutsch geschrieben. All notable changes are listed here, newest first, in German.

Die Abschnitte heißen **Neu**, **Geändert**, **Behoben** und **Sicherheit**. Hinter jeder Version steht ein Vergleich mit der vorigen: Er zeigt jede einzelne Änderung.

## [Unveröffentlicht]

## [0.1.1002] - 2026-12-19

Größere Runde an Verbesserungen: Weitere KIs laufen deutlich zuverlässiger, der Chat zeigt Markdown, und die Arbeitsumgebung der KIs bringt viel mehr Werkzeuge mit.

### Neu
- Weitere KI (OpenAI-Schnittstelle): Adresse und Schlüssel genügen. Metope holt die Modelle hinter der Adresse, sortiert sie nach stark, mittel und schwach und aktualisiert die Liste täglich. Die Liste ist kurz gehalten (höchstens drei Modelle je Stufe); unter „KI-Listen“ lässt sich auf „Vollständig“ umschalten.
- Antworten im Manager-Chat und im Chat-Archiv erscheinen als Markdown: Überschriften, Listen, Tabellen und Code-Kästen mit Kopierknopf. Der Datei-Leser zeigt jetzt ebenfalls Tabellen.
- Beim Darüberfahren über eine Chat-Nachricht erscheinen Uhrzeit sowie Knöpfe zum Kopieren und Antworten; bei eigenen Nachrichten außerdem „Erneut senden“. Schlägt eine Antwort fehl, lässt sich die Frage mit einem Klick noch einmal senden.
- Gemeinsame Antwort-Prüfung für alle KIs: Leere Antworten, reiner Maschinentext oder bloße Ankündigungen gelten nicht mehr als fertig. Im Chat wird einmal nachgefragt, danach übernimmt die nächste verbundene KI.
- Die Arbeitsumgebung der KIs bringt viel mehr mit: Rust, Node 24, Go, Java mit Maven, .NET 10, PHP, Ruby, Lua, C++ mit CMake, Tauri-Bibliotheken, gängige Python-Pakete (jetzt mit pip und venv), Datenbank-Programme, ffmpeg und ImageMagick.
- Der Durchlauf-Bericht zeigt je KI und Modell Antworten, Fehlschläge nach Art, Tokens und Erfolgsquote. Jeder Gedanke und Befehl im Verlauf hat eine Uhrzeit.
- Status-Lampen pulsieren weich (nicht bei „Bewegung reduzieren“).
- Ein Update wartet, bis laufende Aufgaben fertig sind. Pausierte Aufgaben werden unterbrochen und machen danach weiter.

### Geändert
- Fällt der Dienst einer KI aus, übernimmt die nächste verbundene KI, statt die Aufgabe bei „Wartet auf dich“ liegen zu lassen. Gibt es keine, wartet der Lauf in der Schlange.
- Weitere KI: kurze Ausfälle werden nach 10, 30 und 90 Sekunden erneut versucht, „zu viele Anfragen“ führen zu Warten statt sofortigem Wechsel, Antworten kommen gestreamt, und ältere Werkzeug-Ergebnisse werden gekürzt, damit weniger Tokens verbraucht werden. Metope merkt sich je Modell die Größe des Kontextfensters.
- Läuft eine KI im Chat in ihre Schritt- oder Zeitgrenze, fragt Metope einmal nach, was gefunden wurde und was offen ist.
- Bei einer weiteren KI zeigt die Modellauswahl keine Stufe „Ohne Nachdenken“ mehr, weil nicht bekannt ist, ob sie denkt.
- Fehlt etwas, das nur der Nutzer liefern kann (Zugangsdaten, Mitschnitt), fragt der Programmierer sofort nach. Ein fehlendes Programm hält keine Aufgabe mehr an.
- Anzeigen, die sich selbst aktualisieren, schauen nach jedem Klick und beim Zurückkehren in den Tab sofort neu nach. Die Zähler im Status folgen dem Board alle 5 Sekunden.
- Das Schließen-Kreuz von Fenstern ohne Formular sitzt wieder oben rechts. Der Projektname auf der Kachel leuchtet beim Darüberfahren nur noch weich.
- Die Seite scrollt nie seitwärts (Mäuse mit Seitenrad).
- Es bleiben 3 Backups und 2 weitere von Sonntagen (vorher 7 und 4). Nach Updates werden alte Images und Bau-Zwischenspeicher gelöscht.

### Behoben
- Auf einem frisch installierten Server meldete die Einrichtung bei „Eigene öffentliche Adresse“ fälschlich, der Port sei belegt.
- Blasse Farben beim ersten Öffnen im dunklen Systemmodus.
- Eine Aufgabe, bei der nichts gebaut wurde, ließ sich mit „So übernehmen“ als erledigt abschließen.
- „Server konnte den Job nicht ausführen“ nach langen Läufen: Fremde Zeichen in Dateien und riesige Bauordner (`target/`, `.venv/`) brachten das Sichern der Arbeit zum Scheitern. Ergebnis und Verbrauch werden jetzt immer gemeldet; sehr große neue Dateien (über 50 MB) und Ordner (über 200 MB) bleiben draußen und stehen im Bericht.
- Wurde das Sichern einmal hart unterbrochen, schlug es danach bei jedem Lauf fehl. Metope räumt die liegengebliebene Sperre jetzt selbst weg.
- Bei einem großen Auftrag im Chat fing der Manager selbst an zu bauen und antwortete nicht. Jetzt beantwortet er Bauaufträge mit Punkten fürs Board.
- „npm install“ scheiterte mit 503, weil der Netzfilter mehr als 8 gleichzeitige Verbindungen abwies (jetzt 16).
- Der Verlauf eines Laufs ging bei einem Neustart des Hubs verloren.
- Im Chat stand bei einer weiteren KI „Weitere KI“ statt ihres Namens. Eine neu verbundene KI erscheint sofort in der Liste.
- „Verbraucht“ je KI in den Einstellungen blieb stehen, bis die Seite neu geladen wurde.
- Lange leere Stellen in Antworten und Gedanken des Managers.
- Der Ring um den Herunterladen-Pfeil bei „Worauf achten“ saß nicht mittig.
- Meldete Claude Code einen Fehler ohne Text, galt das als leere Antwort statt als Fehler.
- Die Seite blieb nach der Rückkehr aus einem anderen Tab oft auf dem alten Stand.
- Ist ein Modell bei Nvidia kurz gestört, versucht es Metope erneut, statt den Lauf abzubrechen.

## [0.1.1001] - 2026-12-15

### Behoben
- Die Neuinstallation auf einem normalen Server (Intel oder AMD, zum Beispiel Ubuntu oder Debian) brach beim Bauen des Mistral-Images ab, weil in der Liste der geprüften Pakete ein Paket fehlte, das nur dort gebraucht wird. Die Installation läuft jetzt durch. Auf dem Raspberry Pi war nichts betroffen.

### Geändert
- Dieses Änderungsprotokoll ist neu im öffentlichen Repository. Jede Version bekommt hier einen Eintrag.

## [0.1.1000] - 2026-12-14

Erste Beta. Alles ist neu.

### Neu
- Projekte mit Manager-Chat, Board und KI-Team: Programmierer, Tester und Prüfer arbeiten in einer Kette, jeder Auftrag in einem eigenen Container ohne Zugang zum Heimnetz.
- Anbindung von Claude, ChatGPT, Mistral und weiteren KIs mit OpenAI-kompatibler Schnittstelle, je Nutzer ein eigenes KI-Konto.
- Dateiablage mit Ordnern und Vorschau, Geräte per SSH mit Konsole im Browser, mehrere Nutzer mit Rollen und zweitem Faktor.
- Verschlüsselte Backups, Einrichtungsassistent, Deutsch und Englisch.
- Zugriff von unterwegs über Cloudflare (Tunnel oder eigene öffentliche Adresse).

### Sicherheit
- Updates installiert Metope nur aus Versionen, die mit dem Schlüssel des Projekts signiert sind.
- Zugangsdaten und Schlüssel der KIs liegen verschlüsselt, Läufe bekommen nie ein Token, nur ein Ticket.

[Unveröffentlicht]: https://github.com/JanisWal/Metope/compare/v0.1.1002...HEAD
[0.1.1002]: https://github.com/JanisWal/Metope/compare/v0.1.1001...v0.1.1002
[0.1.1001]: https://github.com/JanisWal/Metope/compare/v0.1.1000...v0.1.1001
[0.1.1000]: https://github.com/JanisWal/Metope/releases/tag/v0.1.1000
