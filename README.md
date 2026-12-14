<div align="center">

# Metope

**Deine Projektzentrale mit KI-Team – auf deinem eigenen Server.**

Du formulierst, was du brauchst. Ein Manager plant, ein Programmierer setzt um, ein Tester und ein Prüfer kontrollieren.

`Version 0.1.1000` · Beta · Deutsch und Englisch · FSL-1.1

<sub>[Philosophie](#philosophie) · [Funktionen](#was-metope-kann) · [Sicherheit](#sicherheit) · [Installation](#installation) · [Betrieb](#betrieb) · [Entfernen](#entfernen-und-neu-aufsetzen) · [Lizenz](#lizenz) · [English](#english)</sub>

</div>

> [!NOTE]
> **Hinweis:** Versionen mit **0.** sind Beta-Versionen und noch nicht so stabil wie eine Version **1.0**. ChatGPT, Mistral und weitere KIs werden unterstützt, sind aber derzeit noch nicht fortgeschritten erprobt.

---

## Philosophie

**Metope ist das Gehirn, die KI ist die Rechenleistung.** Projektwissen, Regeln, Aufgaben und Ablauf liegen bei dir in Metope, nicht bei einem Anbieter. Deshalb kannst du die KI wechseln, ohne von vorn anzufangen. Und deshalb gilt: Was eine KI darf, entscheidet Metope.

**Ein Arbeitsplatz für Projekte, nicht nur zum Vibe-Coden.** Metope kann Software von einer KI bauen lassen. Es ist aber genauso für alles andere da, was zu einem Projekt gehört: Dateien, Geräte, Pläne, Erinnerungen und ein Manager, mit dem du schreibst. Du kannst auch **selbst programmieren und dabei lernen**: Dann legt der Manager keine Aufgaben für den Programmierer an, sondern Einträge **„Für dich“**, und er unterstützt dich.

---

## Was Metope kann

| | Vorteil |
|---|---|
| 💬 | **Ein durchgehender Faden** je Projekt, auch nach einem KI-Wechsel |
| 🪙 | **Sparsam mit Tokens:** Jede Rolle bekommt nur, was sie braucht |
| 🔁 | **Eine Kette, die selbst nacharbeitet,** bis Tests, Tester und Prüfer zufrieden sind |
| 🔑 | **Dein eigenes KI-Konto,** strikt getrennt von dem anderer Nutzer |
| 🧱 | **Abgeschottete Läufe:** eigener Container und eigenes Netz je Auftrag |
| 🏠 | **Selbst gehostet,** schon auf einem Raspberry Pi |

### 💬 Der Manager: ein Chat, der den Faden behält

- Ein Chat je Projekt für Software, Hardware und Planung
- **Projekterinnerung in Dateien** (Stand, Ziele, Fahrplan, Regeln, Archiv), die der Manager selbst pflegt
- Zerlegt deine Wünsche in kleine, prüfbare Punkte und legt sie aufs Board
- Fragt nach, wenn etwas unklar ist. **Wie selbstständig er entscheidet, legst du fest:** „Fragt auch bei Kleinem“, „Fragt bei Großem“ oder „Entscheidet selbst“. Mit der letzten Stufe läuft ein Projekt ohne dein Zutun durch
- Kennt offene und fertige Punkte, laufende Aufgaben, Fragen der Rollen, Dateien, Geräte und regelmäßige Prüfungen des Projekts
- Schreibt einen kurzen Projektstatus mit Ampel

### 📋 Board und Agentenkette

Das Board ist die Warteschlange: **Fehler, Verbesserungen, Neue Funktionen.** Der Programmierer nimmt sich einen Punkt nach dem anderen.

```mermaid
flowchart LR
    W([Dein Wunsch]) --> B[Board]
    B --> P[Programmierer]
    P --> T{Tests des Projekts}
    T --> V[Tester]
    V --> R[Prüfer]
    R --> M([Übernahme und Dokumentation])
    T -. Mangel .-> P
    V -. Mangel .-> P
    R -. Mangel .-> P
```

- Jeder Mangel geht zurück zum Programmierer, danach läuft die ganze Kette neu
- Tester und Prüfer können Oberflächen in einem **Test-Browser** selbst ansehen
- Jede Aufgabe auf einem eigenen Git-Branch; erst nach dem Okay des Prüfers wird übernommen
- Wünsche aus dem Chat starten sofort oder erst nach deiner Bestätigung, je nach Einstellung
- Kommt eine Aufgabe nicht weiter, erklärt dir der Manager warum und empfiehlt den nächsten Schritt. Bei „Entscheidet selbst“ setzt er ihn um: Die Aufgabe geht noch einmal mit Hinweis zurück. Nach höchstens zwei Wiederholungen wird sie übernommen oder verworfen, sodass nichts bei dir hängen bleibt
- Was nur du in der echten Welt tun kannst, landet unter **„Für dich“**

### 🤖 KI-Anbindung

| KI | Anbindung |
|---|---|
| **Claude** | Abo oder API-Schlüssel |
| **ChatGPT** (über Codex) | Anmeldung mit dem ChatGPT-Konto oder API-Schlüssel |
| **Mistral** | API-Schlüssel |
| **Weitere KIs** | bis zu acht je Nutzer, jede Schnittstelle im OpenAI-Format, auch lokal; Gemini als Vorlage |

- **Eine Standard-KI**, und für jede Rolle auf Wunsch eine andere
- Ist ein Kontingent aufgebraucht, **springt deine nächste verbundene KI ein**
- Ein API-Schlüssel neben dem Abo wird nur so genutzt, wie du es einstellst (kann Zusatzkosten verursachen)
- Modell-Listen kommen von der KI selbst und werden automatisch aktualisiert
- **„KIs pausieren“** friert laufende Agenten ein; der Manager-Chat bleibt nutzbar

Es gelten die Nutzungsbedingungen deines KI-Anbieters.

### 🪙 Sparsam mit Tokens

- **Eigenes Paket je Rolle:** Tester und Prüfer lesen die Änderung und das Testergebnis, nicht den ganzen Projektverlauf
- Die Erinnerung wird **abschnittsweise** gepflegt
- Die Tests eines Projekts führt Metope selbst in einem eigenen Container aus; sie verbrauchen keine KI-Token
- Kleine Änderungen werden ohne Werkzeuge geprüft; **kleine Änderungen ohne Logik** (Aussehen, Texte) gehen mit grünen Tests ohne KI-Tester zum Prüfer
- Der Prüfer schickt nur bei echten Verstößen zurück, und eine Aufgabe geht höchstens dreimal zurück
- Kleine Hilfsaufträge wie der Status laufen mit einem günstigen Modell
- Eigene Werkzeuge einer KI haben Vorrang, Ersatz von Metope gibt es nur bei Bedarf
- **Verbrauchsübersicht** je KI und Rolle

### 📁 Dateien

- Alle Dateitypen, auch große Dateien; abgebrochene Uploads werden fortgesetzt
- Ordner, Bereiche (Erinnerungen, Code, Medien, Dokumente, Links) und eine Explorer-Ansicht
- Vorschau für Bilder, Videos, Audio, PDF und Text
- Die KIs lesen deine Projektdateien, auch Bilder und PDF, **aber nur lesend**
- Auf Wunsch schlägt eine KI eine Ordnerstruktur vor; verschoben wird erst nach deinem Okay

### 🖥️ Geräte

- Geräte per SSH einbinden: Neustart, Herunterfahren, Updates, Einschalten per Netzwerk
- Shell, Dateien und Logs im Browser, **nur für dich**
- Gespeicherte Schlüssel und Passwörter lassen sich **nicht wieder auslesen**
- **Aktionen:** Ohne den folgenden Schalter kann eine KI nur Aktionen anfragen, die du für das Gerät freigegeben hast
- **KI darf hier programmieren (Schalter je Gerät, standardmäßig aus):** Der Programmierer führt dann im Lauf Befehle aus und ändert Dateien auf dem Gerät, als dessen eigener Benutzer, nur mit Schlüssel, nie als Root, und jeder Befehl steht im Protokoll des Geräts
- **Root:** Die KI fragt Root-Befehle einzeln bei dir an (Freigabe im Fenster des Geräts). Wer will, schaltet „Root ohne Rückfrage“ ein
- Geräte in fremden Netzen erreichst du über Tailscale
- Am besten unterstützt: Debian, Ubuntu und Raspberry Pi OS

### 👥 Mehrere Nutzer

- Rollen: Owner, Superadmin, Admin, Nutzer
- Einladungen und „Passwort vergessen“ per E-Mail
- **Zweiter Faktor** (Authenticator-App) für jedes Konto
- Löschst du dein Konto, ist es sofort gesperrt, und nach 30 Tagen sind Projekte und Dateien endgültig weg. Ein Konto, das nur nicht benutzt wird, bleibt unverändert bestehen
- Jeder sieht nur die eigenen Projekte und nutzt das eigene KI-Konto
- Hell und Dunkel, am Computer und am Handy, Deutsch und Englisch je Nutzer

---

## Sicherheit

Metope verwaltet Projekte, Zugangsdaten und Zugriffe auf Geräte und lässt KIs mit eigenen Werkzeugen arbeiten. Sicherheit ist deshalb kein Zusatz, sondern Teil des Aufbaus. Dieser Abschnitt beschreibt, was geschützt ist, wie und wo die Grenzen liegen. Details zu Adressen, Ports und internen Pfaden stehen bewusst nicht hier, die Verfahren und Grundsätze schon.

### Leitgedanken

- **Der Server entscheidet, nicht die KI.** Was eine KI darf, legt Metope fest. Aussagen einer KI über sich selbst (Art, Herkunft, „geprüft“) gelten nie als Nachweis.
- **Jede Komponente bekommt nur die Rechte, die sie braucht.** Container laufen ohne Root-Rechte, mit schreibgeschütztem System, begrenztem Speicher und höchstens einem beschreibbaren Ordner.
- **Standardbausteine statt Eigenbau.** Verschlüsselung kommt aus geprüften Bibliotheken, nicht aus eigenem Code.
- **Wenig Code, wenig Angriffsfläche.** Neue Abhängigkeiten werden einzeln begründet, Versionen sind fest vorgegeben.

### Konten und Anmeldung

- Anmeldung mit E-Mail und Passwort. Passwörter werden nur als Hash gespeichert (scrypt), nie im Klartext.
- Optional ein zweiter Faktor mit Authenticator-App (TOTP). Falsche Codes zählen pro Adresse und pro Konto, jeder Code gilt nur einmal.
- Falsche Anmeldeversuche werden begrenzt. Sitzungen sind nur als Hash gespeichert, enden nach einem Tag ohne Nutzung und spätestens nach einer Woche. Die Cookies sind für Skripte unlesbar und gelten nur für die eigene Seite.
- Anfragen von fremden Webseiten werden abgelehnt. Ernste Aktionen (zum Beispiel Konto löschen, Geräte ändern) verlangen das Passwort erneut.
- Reset-Links und Einladungen sind nur als Hash gespeichert, kurz gültig und einmal nutzbar.
- Es gibt vier Rollen: Owner (genau einer), Superadmin, Admin und Nutzer. Rechte prüft immer der Server, nie die Oberfläche.

### Trennung der Nutzer

Jede Funktion, die Daten liefert oder ändert, prüft den Besitz. Fremde Projekte, Dateien, Geräte und KI-Konten sind nicht sichtbar, die Antwort ist „nicht gefunden“. Dafür gibt es automatisierte Tests mit mehreren Konten, die bei jeder Änderung laufen. Jeder Nutzer verbindet sein eigenes KI-Konto, die Konten sind strikt getrennt.

### KI-Läufe

- **Eigener Container und eigenes Netz je Auftrag.** Ein Lauf erreicht weder andere Läufe noch interne Dienste noch dein Heimnetz. Das Internet erreicht er nur über einen Vermittler, der Ziele prüft.
- **Nur der Programmierer schreibt ins Projekt.** Tester und Prüfer arbeiten auf einer Kopie, die mit dem Lauf gelöscht wird. Zwischen Läufen gibt es nichts gemeinsam Beschreibbares.
- **Keine Zugangsdaten im Lauf.** Ein Lauf bekommt nur ein kurzlebiges Ticket. Das Einsetzen des echten Schlüssels übernimmt ein Zwischendienst, der nur genau die nötigen Anfragen weiterreicht.
- **Begrenzte Mittel.** Speicher, Prozessor, Laufzeit und Verbrauch sind je Lauf begrenzt. Ein Notschalter hält alle Läufe eines Nutzers an.
- **Internet je Rolle.** Tester und Prüfer arbeiten standardmäßig ohne Internet. Wo es an ist, können Läufe öffentliche Webseiten erreichen.
- **Änderungen werden geprüft, bevor sie ins Projekt kommen:** Tests des Projekts, danach Tester und Prüfer, erst dann der Merge.

### Geräte und Zugriffe

- Jede Verbindung zu einem Gerät läuft über einen eigenen Dienst, den **Vermittler**. Nur er kennt die Schlüssel und Passwörter der Geräte. Befehle der Knöpfe stammen aus einer festen Liste, nie aus Text eines Nutzers oder einer KI.
- Der Vermittler prüft Ziele und Hostschlüssel selbst und verbindet nie in das Docker-Netz oder zu internen Adressen. Private Adressen brauchen die Freigabe des Owners.
- **Geheimnisse sind nicht auslesbar**, nur ersetzbar oder löschbar. Ein Passwort für Konsole oder Dateien ist für den Menschen bestimmt, die KI sieht keines.
- Soll eine KI auf einem Gerät Befehle ausführen, schaltest du das je Gerät ein. Das gilt nur mit Schlüssel (nie mit Passwort), nur für einen Benutzer ohne Root-Rechte und wird bei jedem Aufruf erneut geprüft. Alles wird protokolliert.
- Über Tailscale oder Headscale dürfen Geräte nur vom Server aus erreicht werden, nie untereinander und nie in Richtung Server.

### Verschlüsselung: was, wo und wie

| Daten | Unterwegs | Auf dem Server |
|---|---|---|
| Anmelde-Passwort | HTTPS | Hash (scrypt) |
| Konsole auf einem Gerät | im Browser verschlüsselt, bis zum Vermittler durchgehend | wird nicht gespeichert |
| Zugangsdaten für Geräte | im Browser verschlüsselt (AES-256-GCM, Schlüssel per RSA-OAEP) | verschlüsselt (age, X25519), nur der Vermittler kann öffnen |
| API-Schlüssel der KIs | im Browser verschlüsselt, nur der Runner kann öffnen | verschlüsselt gespeichert |
| Sitzungen, Reset-Links, Codes | HTTPS | nur als Hash |
| Chat, Board, Dateien | HTTPS | auf dem Datenträger, siehe unten |
| Backups | – | verschlüsselt, der Server kennt nur den öffentlichen Schlüssel |

Der Web-Dienst kann Geheimnisse nur **einschließen, nicht öffnen**. Wer ihn übernimmt oder eine Kopie der Datenbank besitzt, bekommt damit keine Zugangsdaten. Den privaten Schlüssel für Geräte hat nur der Vermittler, den für KI-Schlüssel nur der Runner.

**Chat, Board und Dateien** sind nicht Ende-zu-Ende verschlüsselt, weil Metope sie lesen muss, um damit zu arbeiten. Wer den Server kontrolliert, kann sie lesen.

### Zugriff von außen

- Beim Betrieb zu Hause öffnet Metope **keine Ports in deinem Router**. Der Zugriff von außen läuft über einen ausgehenden Tunnel, über Tailscale oder nur im Heimnetz.
- Die Einrichtung des ersten Kontos ist nach dem Start nur eine Stunde offen und nur aus privaten Netzen erreichbar.
- Es gelten strenge Regeln für Inhalte der Seite: Skripte kommen nur aus eigenen Dateien, nie inline.

> [!IMPORTANT]
> **Zugriff über Cloudflare (Tunnel oder Proxy):** Cloudflare beendet die HTTPS-Verbindung und sieht den Datenverkehr dort unverschlüsselt. Das betrifft Chat, Board, Dateien und die Anmeldung. Geräte-Zugangsdaten, KI-Schlüssel und die Konsole sind davon ausgenommen, weil sie schon im Browser verschlüsselt werden. Auch dieser Schutz gilt nur, solange niemand die Seite auf dem Weg verändert. Wer Cloudflare ausschließen will, nutzt Metope im Heimnetz, über Tailscale oder über eine eigene Adresse ohne Cloudflare.

### Updates

Updates werden vor der Installation auf eine **Signatur** geprüft. Eine neue Version aus einem übernommenen Repository wird nicht installiert. Vor jedem Update entsteht ein Backup, bei Fehlern geht Metope automatisch zur vorigen Version zurück.

### Datenträger verschlüsseln

Die Daten liegen auf dem Datenträger des Servers im Klartext, wie bei jedem Dienst dieser Art. Wer den Datenträger physisch bekommt, kann sie lesen. Dagegen hilft die Verschlüsselung des ganzen Datenträgers. Sie gehört zum Betriebssystem und wird bewusst nicht von Metope verwaltet, weil ein Fehler dabei den Start des Servers verhindern kann. Zwei bewährte Wege ohne Eingabe nach jedem Neustart:

- **Virtuelle Maschine mit TPM:** Der Schlüssel ist an einen (virtuellen) Sicherheitschip gebunden, der Server entsperrt sich allein, der Datenträger lässt sich auf anderer Hardware nicht öffnen (`systemd-cryptenroll`). Das ist der einfachste Weg und am besten bei der Neuinstallation einzurichten.
- **Raspberry Pi oder Hardware ohne TPM:** Ein zweites Gerät im Netz liefert den Schlüssel beim Start (Clevis mit Tang). Ist dieses Gerät nicht erreichbar, bleibt der Datenträger zu, das Gerät sollte also zuverlässig laufen.

Das schützt gegen den Verlust des Datenträgers oder die Weitergabe eines VM-Abbilds, nicht gegen Angriffe auf den laufenden Server und nicht gegen den, der den Host betreibt.

### Grenzen

- Wer den Server betreibt, kann auf alle Daten zugreifen. Admins können rangniedrigeren Konten ein neues Passwort geben.
- Eine KI sieht, was sie bearbeitet. Das geht an ihren Anbieter und unterliegt dessen Bedingungen.
- Wer eine Geräte-KI einschaltet, gibt ihr die Rechte des gewählten Benutzers auf diesem Gerät.
- Ein Gerät mit Root-Rechten kann die Ausgaben seiner eigenen Befehle fälschen. Andere Geräte und den Server erreicht es dadurch nicht.

---

## Installation

### Voraussetzungen

| | |
|---|---|
| **Gerät** | Raspberry Pi (ab 1 GB, besser 2 GB) oder Linux-Server, 64 Bit |
| **System** | Raspberry Pi OS Lite (64 Bit), Debian oder Ubuntu |
| **Speicherplatz** | mindestens 12 GB frei; eine SSD wird empfohlen |
| **Docker** | Version 28 oder neuer; fehlt Docker, installiert es das Skript |

### 1 · Server vorbereiten

Beim Raspberry Pi schreibst du mit dem **Raspberry Pi Imager** „Raspberry Pi OS Lite (64-bit)“ auf die Karte oder SSD. Dort legst du Benutzer und WLAN fest und schaltest SSH ein. Dann verbindest du dich:

```bash
ssh benutzer@hostname.local
```

### 2 · Installieren

```bash
curl -fsSL https://raw.githubusercontent.com/JanisWal/Metope/main/install.sh | sudo bash
```

Fehlt `curl`:

```bash
sudo apt-get install -y curl
```

Das erste Bauen dauert auf einem Raspberry Pi eine Weile, Zeit für einen Kaffee. Am Ende nennt das Skript eine Adresse wie `http://<IP des Servers>:8080`.

### 3 · Einrichten

Öffne die Adresse im Browser. Ein Assistent führt durch alles, jeder Schritt hat eine Anleitung zum Aufklappen:

1. Prüfung des Servers
2. Erstes Konto anlegen **oder ein Backup einspielen**
3. Zugriff von unterwegs
4. E-Mail-Versand (mit [Resend](https://resend.com))
5. Backup
6. KI verbinden

Alles nach dem ersten Konto kannst du überspringen und später nachholen. Einmal eingerichtet, läuft Metope dann weitgehend von allein.

> [!WARNING]
> Die Einrichtung ist nach dem Start **eine Stunde** offen. Hat dein Server eine öffentliche IP-Adresse, lege das erste Konto **sofort** an: Bis dahin könnte das jeder tun, der die Adresse erreicht.

### Zugriff von unterwegs

| Weg | Wann |
|---|---|
| **Nur Heimnetz** | du brauchst keinen Zugriff von außen (ohne Domain und HTTPS, nur im eigenen Netz erreichbar) |
| **Cloudflare Tunnel** | Server zu Hause, ohne offene Ports am Router |
| **Eigene öffentliche IP** | gemieteter Server, abgesichert über Cloudflare |

Für die beiden letzten Wege brauchst du eine eigene Domain. Registrieren kannst du sie bei einem beliebigen Anbieter, zum Beispiel Cloudflare, Porkbun, Namecheap, INWX oder IONOS. Die DNS-Verwaltung der Domain muss bei Cloudflare liegen: Du trägst dafür die Nameserver von Cloudflare bei deinem Anbieter ein.

---

## Betrieb

**Aktualisieren:** *Verwaltung → System → Version → Aktualisieren.* Scheitert ein Update, läuft wieder die vorige Version.

**Backup:** *Verwaltung → Backup.*
- Verschlüsselt mit einem **Wiederherstellungsschlüssel, der nur einmal angezeigt wird.** Bewahre ihn sicher auf, ohne ihn ist das Backup nicht zu öffnen.
- Nach Zeitplan oder auf Knopfdruck, auf Wunsch zusätzlich auf ein Laufwerk oder NAS
- Zwei Arten: **Daten + Einstellungen** für einen Umzug, **Nur Daten** für ein bereits eingerichtetes Gerät
- Einspielen im Assistenten oder in der Verwaltung

### Entfernen und neu aufsetzen

Ein Befehl entfernt Metope vollständig: Container, Images, Netze, Daten, Anmeldungen und den Metope-Ordner. Docker und andere Programme auf dem Server bleiben. Vorher fragt das Skript und verlangt, dass du `LÖSCHEN` eintippst.

```bash
sudo bash /opt/metope/app/uninstall.sh
```

Mit `--keep-backups` bleiben die Backups im Ordner `/opt/metope/backups` erhalten:

```bash
sudo bash /opt/metope/app/uninstall.sh --keep-backups
```

**Wenn du den Server neu aufsetzt:** Erstelle zuerst ein Backup (*Verwaltung → Backup*, Art **Daten + Einstellungen**) und kopiere die Backup-Datei **und den Wiederherstellungsschlüssel** an einen sicheren Ort außerhalb des Servers. Danach Metope entfernen oder den Server frisch installieren, wie oben beschrieben, und im Einrichtungsassistenten statt eines neuen Kontos **das Backup einspielen**.

---

## Lizenz

[Functional Source License 1.1](LICENSE) (FSL-1.1-ALv2). Der Quellcode ist öffentlich einsehbar (Source-available, kein klassisches Open Source). Du darfst Metope nutzen, ändern und weitergeben, auch in Unternehmen für den internen Gebrauch und für Lehre und Forschung. Ebenso erlaubt sind Dienstleistungen für Nutzer, die Metope selbst betreiben, zum Beispiel Einrichtung und Support. **Nicht erlaubt** ist, Metope oder eine Ableitung davon als konkurrierendes Produkt oder konkurrierenden Dienst an Dritte zu verkaufen. Zwei Jahre nach der Veröffentlichung einer Version wird diese Version zusätzlich unter der Apache-Lizenz 2.0 nutzbar.

Mitgeliefert und unverändert: xterm.js mit zwei Zusätzen (MIT, `web/app/static/xterm-MIT.txt`) und die Schrift JetBrains Mono (SIL OFL 1.1, `web/app/static/jetbrains-mono-OFL.txt`).

---

# English

**Your project hub with an AI team, on your own server.**

You describe what you need. A manager plans, a programmer implements, a tester and a reviewer check the result.

`Version 0.1.1000` · Beta · German and English · FSL-1.1

<sub>[Philosophy](#philosophy) · [Features](#what-metope-does) · [Security](#security) · [Installation](#installing-metope) · [Operation](#operation) · [Removal](#removal-and-reinstalling) · [License](#license) · [Deutsch](#metope)</sub>

> [!NOTE]
> **Note:** Versions starting with **0.** are beta versions and not yet as stable as a version **1.0**. ChatGPT, Mistral and other AIs are supported, but have not yet been tested as extensively.

---

## Philosophy

**Metope is the brain, the AI is the computing power.** Project knowledge, rules, tasks and workflow live with you in Metope, not with a provider. That is why you can switch the AI without starting over. It is also why Metope, not the AI, decides what an AI may do.

**A workspace for projects, not only for vibe coding.** Metope can have an AI build software. It is just as suited to everything else a project involves: files, devices, plans, memory and a manager you chat with. You can also **program yourself and learn while doing so**: the manager then creates no tasks for the programmer, but entries **"For you"**, and supports you.

---

## What Metope does

| | Benefit |
|---|---|
| 💬 | **One continuous thread** per project, even after switching AI |
| 🪙 | **Economical with tokens:** every role gets only what it needs |
| 🔁 | **A chain that reworks by itself** until tests, tester and reviewer are satisfied |
| 🔑 | **Your own AI account,** strictly separated from other users |
| 🧱 | **Isolated runs:** its own container and network for every job |
| 🏠 | **Self-hosted,** even on a Raspberry Pi |

### 💬 The manager: a chat that keeps the thread

- One chat per project for software, hardware and planning
- **Project memory in files** (status, goals, roadmap, rules, archive) that the manager maintains itself
- Breaks your requests into small, verifiable items and puts them on the board
- Asks when something is unclear. **You decide how independently it acts:** "Asks even about small things", "Asks about big things" or "Decides on its own". With the last level a project runs through without your involvement
- Knows open and finished items, running tasks, questions from the roles, files, devices and recurring checks of the project
- Writes a short project status with a traffic light

### 📋 Board and agent chain

The board is the queue: **bugs, improvements, new features.** The programmer takes one item at a time.

```mermaid
flowchart LR
    W([Your request]) --> B[Board]
    B --> P[Programmer]
    P --> T{Project tests}
    T --> V[Tester]
    V --> R[Reviewer]
    R --> M([Merge and documentation])
    T -. Defect .-> P
    V -. Defect .-> P
    R -. Defect .-> P
```

- Every defect goes back to the programmer, then the whole chain runs again
- Tester and reviewer can look at interfaces themselves in a **test browser**
- Every task on its own Git branch; changes are merged only after the reviewer's approval
- Requests from the chat start immediately or only after your confirmation, depending on the setting
- If a task gets stuck, the manager explains why and recommends the next step. With "Decides on its own" it carries the step out: the task goes back once more with a hint. After at most two repetitions it is accepted or dropped, so nothing is left hanging with you
- What only you can do in the real world ends up under **"For you"**

### 🤖 AI connections

| AI | Connection |
|---|---|
| **Claude** | Subscription or API key |
| **ChatGPT** (via Codex) | Sign-in with the ChatGPT account or API key |
| **Mistral** | API key |
| **Other AIs** | up to eight per user, any interface in the OpenAI format, also local; Gemini as a template |

- **One default AI**, and a different one for each role if you like
- If a quota is used up, **your next connected AI steps in**
- An API key alongside a subscription is used only as you set it (may cause additional costs)
- Model lists come from the AI itself and are updated automatically
- **"Pause AIs"** freezes running agents; the manager chat stays usable

The terms of use of your AI provider apply.

### 🪙 Economical with tokens

- **Its own package per role:** tester and reviewer read the change and the test result, not the whole project history
- Memory is maintained **section by section**
- The tests of a project are run by Metope itself in a separate container; they use no AI tokens
- Small changes are checked without tools; **small changes without logic** (appearance, texts) go to the reviewer with green tests and without an AI tester
- The reviewer sends work back only for real violations, and a task goes back at most three times
- Small helper jobs such as the status run with an inexpensive model
- An AI's own tools take precedence; Metope provides a replacement only when needed
- **Usage overview** per AI and role

### 📁 Files

- All file types, also large files; interrupted uploads are resumed
- Folders, areas (memory, code, media, documents, links) and an explorer view
- Preview for images, videos, audio, PDF and text
- The AIs read your project files, including images and PDF, **but read-only**
- On request an AI proposes a folder structure; nothing is moved until you approve

### 🖥️ Devices

- Connect devices via SSH: restart, shut down, updates, wake over the network
- Shell, files and logs in the browser, **for you only**
- Stored keys and passwords **cannot be read back**
- **Actions:** without the switch below, an AI can only request actions that you have released for the device
- **AI may program here (switch per device, off by default):** the programmer then runs commands and changes files on the device during a run, as the device's own user, with a key only, never as root, and every command is written to the device log
- **Root:** the AI asks for root commands one at a time (approval in the device window). If you prefer, switch on "Root without asking"
- Devices in other networks are reached through Tailscale
- Best supported: Debian, Ubuntu and Raspberry Pi OS

### 👥 Multiple users

- Roles: Owner, Superadmin, Admin, User
- Invitations and "forgot password" by email
- **Second factor** (authenticator app) for every account
- If you delete your account it is blocked at once, and after 30 days projects and files are gone for good. An account that is merely unused stays unchanged
- Everyone sees only their own projects and uses their own AI account
- Light and dark, on computer and phone, German and English per user

---

## Security

Metope manages projects, credentials and access to devices and lets AIs work with their own tools. Security is therefore not an add-on but part of the design. This section describes what is protected, how, and where the limits are. Details such as addresses, ports and internal paths are deliberately not given here, but the methods and principles are.

### Guiding principles

- **The server decides, not the AI.** What an AI may do is set by Metope. Statements an AI makes about itself (kind, origin, "verified") never count as proof.
- **Every component gets only the rights it needs.** Containers run without root rights, with a read-only system, limited memory and at most one writable folder.
- **Standard building blocks instead of home-grown code.** Encryption comes from audited libraries, not from our own code.
- **Little code, little attack surface.** New dependencies are justified individually, versions are pinned.

### Accounts and sign-in

- Sign-in with email and password. Passwords are stored only as a hash (scrypt), never in plain text.
- Optional second factor with an authenticator app (TOTP). Wrong codes count per address and per account, and each code works only once.
- Failed sign-in attempts are limited. Sessions are stored only as a hash, end after a day without use and after one week at the latest. Cookies are unreadable for scripts and apply only to the site itself.
- Requests from other websites are rejected. Serious actions (for example deleting an account or changing devices) ask for the password again.
- Reset links and invitations are stored only as a hash, valid for a short time and usable once.
- There are four roles: Owner (exactly one), Superadmin, Admin and User. Permissions are always checked by the server, never by the interface.

### Separation of users

Every function that returns or changes data checks ownership. Other people's projects, files, devices and AI accounts are not visible; the answer is "not found". Automated tests with several accounts cover this and run on every change. Each user connects their own AI account, and the accounts are strictly separated.

### AI runs

- **Own container and own network per job.** A run reaches neither other runs nor internal services nor your home network. It reaches the internet only through an intermediary that checks destinations.
- **Only the programmer writes to the project.** Tester and reviewer work on a copy that is deleted with the run. Between runs there is nothing shared and writable.
- **No credentials in the run.** A run gets only a short-lived ticket. Inserting the real key is done by an intermediate service that passes on exactly the necessary requests.
- **Limited resources.** Memory, processor, runtime and usage are limited per run. An emergency switch stops all runs of a user.
- **Internet per role.** Tester and reviewer work without internet by default. Where it is on, runs can reach public web pages.
- **Changes are checked before they enter the project:** project tests, then tester and reviewer, and only then the merge.

### Devices and access

- Every connection to a device goes through a dedicated service, the **broker**. Only it knows the keys and passwords of the devices. Commands behind the buttons come from a fixed list, never from text written by a user or an AI.
- The broker checks destinations and host keys itself and never connects into the Docker network or to internal addresses. Private addresses need the owner's approval.
- **Secrets cannot be read out**, only replaced or deleted. A password for console or files is meant for the human; the AI never sees one.
- If an AI should run commands on a device, you switch that on per device. It works only with a key (never with a password), only for a user without root rights, and is checked again on every call. Everything is logged.
- Over Tailscale or Headscale, devices may only be reached from the server, never from each other and never towards the server.

### Encryption: what, where and how

| Data | In transit | On the server |
|---|---|---|
| Sign-in password | HTTPS | Hash (scrypt) |
| Console on a device | encrypted in the browser, end to end up to the broker | not stored |
| Credentials for devices | encrypted in the browser (AES-256-GCM, key via RSA-OAEP) | encrypted (age, X25519), only the broker can open them |
| API keys of the AIs | encrypted in the browser, only the runner can open them | stored encrypted |
| Sessions, reset links, codes | HTTPS | hash only |
| Chat, board, files | HTTPS | on the storage device, see below |
| Backups | – | encrypted, the server knows only the public key |

The web service can only **lock secrets away, not open them**. Whoever takes over the web service or owns a copy of the database gets no credentials from it. The private key for devices is held only by the broker, the one for AI keys only by the runner.

**Chat, board and files** are not end-to-end encrypted, because Metope has to read them to work with them. Whoever controls the server can read them.

### Access from outside

- When run at home, Metope opens **no ports in your router**. Access from outside runs through an outgoing tunnel, through Tailscale, or only on the home network.
- Setting up the first account is open for one hour after the start and only from private networks.
- Strict rules apply to page content: scripts come only from own files, never inline.

> [!IMPORTANT]
> **Access through Cloudflare (tunnel or proxy):** Cloudflare terminates the HTTPS connection and sees the traffic there unencrypted. This affects chat, board, files and sign-in. Device credentials, AI keys and the console are excluded, because they are already encrypted in the browser. Even this protection applies only as long as nobody alters the page on its way. Whoever wants to rule out Cloudflare uses Metope on the home network, over Tailscale or through an own address without Cloudflare.

### Updates

Updates are checked for a **signature** before installation. A new version from a taken-over repository is not installed. A backup is made before every update, and if something fails Metope automatically returns to the previous version.

### Encrypting the storage device

The data lies unencrypted on the server's storage device, as with any service of this kind. Whoever physically obtains the device can read it. Encrypting the whole device helps against that. It is part of the operating system and is deliberately not managed by Metope, because a mistake there can stop the server from starting. Two proven ways without entering a password after each restart:

- **Virtual machine with TPM:** the key is bound to a (virtual) security chip, the server unlocks itself, and the device cannot be opened on other hardware (`systemd-cryptenroll`). This is the simplest way and best set up at installation.
- **Raspberry Pi or hardware without TPM:** a second device on the network delivers the key at startup (Clevis with Tang). If that device cannot be reached, the storage stays locked, so it should run reliably.

This protects against loss of the storage device or passing on a VM image, not against attacks on the running server and not against whoever operates the host.

### Limits

- Whoever operates the server can access all data. Admins can set a new password for lower-ranking accounts.
- An AI sees what it works on. That goes to its provider and is subject to its terms.
- Whoever switches on a device AI gives it the rights of the chosen user on that device.
- A device with root rights can forge the output of its own commands. It does not reach other devices or the server through that.

---

## Installing Metope

### Requirements

| | |
|---|---|
| **Device** | Raspberry Pi (from 1 GB, better 2 GB) or Linux server, 64-bit |
| **System** | Raspberry Pi OS Lite (64-bit), Debian or Ubuntu |
| **Storage** | at least 12 GB free; an SSD is recommended |
| **Docker** | version 28 or newer; if Docker is missing, the script installs it |

### 1 · Prepare the server

On a Raspberry Pi, use the **Raspberry Pi Imager** to write "Raspberry Pi OS Lite (64-bit)" to the card or SSD. There you set the user and Wi-Fi and switch on SSH. Then you connect:

```bash
ssh user@hostname.local
```

### 2 · Install

```bash
curl -fsSL https://raw.githubusercontent.com/JanisWal/Metope/main/install.sh | sudo bash
```

If `curl` is missing:

```bash
sudo apt-get install -y curl
```

The first build takes a while on a Raspberry Pi, time for a coffee. At the end the script prints an address like `http://<IP of the server>:8080`.

### 3 · Set up

Open the address in a browser. A wizard guides you through everything, and every step has a guide you can unfold:

1. Server check
2. Create the first account **or restore a backup**
3. Access from outside
4. Email delivery (with [Resend](https://resend.com))
5. Backup
6. Connect an AI

Everything after the first account can be skipped and done later. Once set up, Metope then largely runs by itself.

> [!WARNING]
> Setup stays open for **one hour** after the start. If your server has a public IP address, create the first account **immediately**: until then anyone who can reach the address could do it.

### Access from outside

| Way | When |
|---|---|
| **Home network only** | you need no access from outside (no domain and no HTTPS, reachable only on your own network) |
| **Cloudflare Tunnel** | server at home, without open ports on the router |
| **Own public IP** | rented server, protected through Cloudflare |

For the last two ways you need your own domain. You can register it with any provider, for example Cloudflare, Porkbun, Namecheap, INWX or IONOS. The DNS management of the domain must be with Cloudflare: you enter Cloudflare's name servers at your provider.

---

## Operation

**Update:** *Administration → System → Version → Update.* If an update fails, the previous version runs again.

**Backup:** *Administration → Backup.*
- Encrypted with a **recovery key that is shown only once.** Keep it safe; without it the backup cannot be opened.
- On a schedule or at the press of a button, optionally also to a drive or NAS
- Two kinds: **Data + settings** for a move, **Data only** for a device that is already set up
- Restore in the wizard or in the administration

### Removal and reinstalling

One command removes Metope completely: containers, images, networks, data, sign-ins and the Metope folder. Docker and other programs on the server stay. Beforehand the script asks and requires you to type `LÖSCHEN` ("delete").

```bash
sudo bash /opt/metope/app/uninstall.sh
```

With `--keep-backups` the backups in the folder `/opt/metope/backups` are kept:

```bash
sudo bash /opt/metope/app/uninstall.sh --keep-backups
```

**If you set up the server again:** first create a backup (*Administration → Backup*, kind **Data + settings**) and copy the backup file **and the recovery key** to a safe place outside the server. Then remove Metope or install the server fresh as described above, and in the setup wizard **restore the backup** instead of creating a new account.

---

## License

[Functional Source License 1.1](LICENSE) (FSL-1.1-ALv2). The source code is publicly viewable (source-available, not classic open source). You may use, modify and redistribute Metope, including in companies for internal use and for teaching and research. Services for users who run Metope themselves, such as setup and support, are also permitted. **Not permitted** is selling Metope or a derivative of it to third parties as a competing product or service. Two years after the release of a version, that version also becomes usable under the Apache License 2.0.

Bundled and unchanged: xterm.js with two additions (MIT, `web/app/static/xterm-MIT.txt`) and the font JetBrains Mono (SIL OFL 1.1, `web/app/static/jetbrains-mono-OFL.txt`).
