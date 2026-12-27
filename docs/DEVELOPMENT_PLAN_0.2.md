# Entwicklungsplan für Wave Studio 0.2

Stand: 19. Oktober 2026. Ausgangspunkt: Wave Studio 0.1.0 und WaveSimulator2D 0.1.0.dev5.

Dieser Plan konkretisiert den ausgewählten Umfang aus [REQUIREMENTS.md](REQUIREMENTS.md#24-festgelegter-funktionsumfang-für-version-02). Er beschreibt Arbeitspakete, Reihenfolge und Abnahme. Den laufenden Bearbeitungsstatus führt ausschließlich [ROADMAP.md](ROADMAP.md). Die nachfolgenden Detailfestlegungen sind der vorgeschlagene technische Zuschnitt für die Umsetzung; die vier Funktionsbereiche sind vom Nutzer festgelegt.

## 1. Ziel und verbindlicher Umfang

Version 0.2 erweitert die frei gestaltbaren Wellenexperimente um:

1. **Freies Malen und Bildimport:** selbst gezeichnete oder importierte Hindernisse und Materialbereiche.
2. **Weitere Strahlquellen:** gerichtete homogene Strahlen und Gaußstrahlen zusätzlich zu Punkt- und Linienquellen.
3. **Weitere Linsen:** plankonvexe, bikonkave, plankonkave und Meniskuslinsen zusätzlich zur vorhandenen bikonvexen Linse.
4. **Pulsbetrieb für jede Quelle:** Punkt, Linie, homogener Strahl und Gaußstrahl jeweils als Dauerquelle oder einzelne Pulsquelle.

Die Quelle besitzt unabhängig voneinander ein **räumliches Profil** und einen **zeitlichen Verlauf**. Pulsbetrieb ist eine Eigenschaft jeder Quelle und kein eigener, eingeschränkter Quelltyp.

Der bestehende skalare, lineare 2D-Modellbereich, die englische Oberfläche und eine aktive Simulation bleiben die Grundlage. Prismen, Dispersion, neue Spiegelmodelle, Fourier-Oberfläche, Parameterreihen, Videoexport, fortsetzbare Wellenfelder und 3D gehören nicht zu diesem Release. Interne Zeitreihen und Spektralanalysen für die physikalische Prüfung sind zulässig, ohne daraus weitere Produktoberflächen abzuleiten.

## 2. Ausgangslage und technische Konsequenzen

| Vorhanden | Konsequenz für 0.2 |
| --- | --- |
| `SourceObject` und Engine-`Source` unterscheiden Punkt/Linie bisher nur über `end`; die Zeitfunktion ist fest im Solver als Sinus hinterlegt. | Profil und Zeitfunktion explizit modellieren; bestehende Parameter und Anregungsnormierung bei der Migration erhalten. |
| Die additive Linienquelle strahlt in beide Richtungen. | Eine gerichtete Strahlquelle braucht eine gesondert geprüfte Einspeisung. Eine umbenannte Linienquelle genügt nicht. |
| `LensObject` besitzt einen Radius und eine daraus abgeleitete Dicke; `lens_vertices()` erzeugt nur symmetrisch bikonvexe Konturen. | Allgemeine Zweiflächen-Geometrie mit expliziter Dicke einführen; alte Konturen unverändert migrieren. |
| `prepare_scene()` verarbeitet Materialpolygone, rechteckige Wände und Punkt-/Linienquellen. | Ein gemeinsamer Vorbereitungsweg muss Masken und neue Quellen ergänzen; kein zweiter Solver. |
| Die historische Engine-Klasse `StaticImageScene` kodiert Quellen, Material und Dämpfung in Farbkanälen und überschreibt Feldwerte. | Nicht als neue Studio-Bildschnittstelle übernehmen. Bildimport erzeugt ausdrücklich ausgewählte statische Material- oder Wandmasken. |
| Projekte sind JSON-Version 1 mit 8-MiB-Grenze; Referenzen enthalten Szenenmetadaten. | Dateiversion 2 mit eingebetteten, gemeinsam verwendeten Maskendaten sowie Migration und begrenzter Dekompression. |
| Qualitätswahl und Speicherabschätzung berücksichtigen bisher die alten Objektarten und numerischen Grundpuffer. | Maskenstrukturen, Linsendicken, Strahlbreiten, Pulsbandbreite und zusätzliche Arbeitspuffer berücksichtigen. |

Die Engine bleibt unabhängig von Qt und Studio. Bilddateien dekodiert Studio; die Engine erhält validierte Maskenarrays und numerische Quellenbeschreibungen. Die vorhandenen Grenzen zwischen physikalischer Änderung, Detektoränderung und Darstellungsänderung gelten weiter; siehe [ARCHITECTURE.md](ARCHITECTURE.md) und [CONTRACT.md](CONTRACT.md).

## 3. Fachlicher Zuschnitt der vier Funktionen

### 3.1 Freies Malen und Bildimport — V02-F01

**Gemeinsames Objekt:** Eine Rastermaske besitzt eine feste Pixelauflösung, Position, physikalische Breite/Höhe und Rotation. Ein gesetztes Pixel gehört zum Objekt; ein ungesetztes Pixel verändert darunterliegende Objekte nicht. Die Maske bleibt unabhängig vom Simulationsgitter gespeichert.

- Zwei Modi: **undurchlässige Wand** oder **Material** mit konstantem Brechungsindex und optionaler Dämpfungsrate je Maskenobjekt. Mehrere Materialien entstehen durch mehrere Objekte.
- Malwerkzeuge: runder Pinsel, Radierer, einstellbarer Durchmesser in Projektlängen und sichtbare Pinselvorschau. Ein Ziehvorgang ergibt genau einen Undo-Schritt; Escape verwirft den laufenden Strich.
- Eine neue Zeichenebene erhält vor dem Malen Ausdehnung und Maskenauflösung. Pixelgröße und kleinste auflösbare Struktur werden angezeigt. Verfeinern der Simulation ergänzt keine Bilddetails.
- PNG- und JPEG-Import mit Vorschau, Orientierungskorrektur, Grauwertschwelle, invertierter Auswahl und Wahl des Wand-/Materialmodus. Transparente Pixel bleiben leer; die Alphaauswahl wird binär und in der Vorschau sichtbar festgelegt.
- Importierte Bilder werden nach der Konvertierung mit denselben Malwerkzeugen bearbeitet. Position, Größe, Rotation und Materialwerte sind numerisch einstellbar; das Seitenverhältnis bleibt standardmäßig gesperrt.
- Bilddaten sind vollständig im Projekt enthalten. Nach Speichern ist die ursprüngliche Bilddatei zum Öffnen und Simulieren nicht mehr erforderlich. Die beim Import bestätigte binäre Maske ist maßgeblich; die Originaldatei muss nicht zusätzlich eingebettet werden.
- Materialmasken und Vektormaterialien folgen derselben Objekt-Reihenfolge: das spätere Material ersetzt Index und Dämpfung gemeinsam. Alle Wandmasken werden mit den bisherigen Wänden vereinigt und setzen unabhängig von der Materialreihenfolge `u = 0` durch.
- Rasterisierung über die inverse Objekttransformation an den Zellzentren mit binärer Pixelzuordnung. Kein Alpha-Mischen physikalischer Koeffizienten. Bildzeilen oben/unten werden ausdrücklich auf die Projektkoordinaten mit y nach oben abgebildet.
- Physikalisches Malen und Importbestätigung nur vor Run oder nach Pause. Während des Strichs ausschließlich Vorschau; nach Bestätigung einmalige Invalidierung. Ein ungültiger Strich, etwa über einer Quelle, ersetzt den letzten gültigen Stand nicht.

**Anfängliche Ressourcenbudgets:** Eingangsdatei höchstens 16 MiB und 4096 × 4096 dekodierte Pixel; kanonische Maske höchstens 2048 × 2048; zusammen höchstens 16 Millionen Maskenpixel einschließlich der von Referenzen benötigten Assets. Größere Vorlagen können im Importdialog ausdrücklich verkleinert werden. Projekt- und Recovery-Dateien erhalten eine gemeinsame 32-MiB-Grenze. Diese Startwerte werden in V02-00 gegen die Zielhardware geprüft und vor den Akzeptanzläufen festgeschrieben.

**Abnahme:** Ein gezeichneter und ein importierter Doppelspalt sind speicherbar, nach Entfernung der Originaldatei erneut simulierbar und bei identischer Maske numerisch identisch. Asymmetrische Testbilder prüfen Orientierung und Transformation. Wand-/Materialüberlagerung, Radieren, Undo/Redo, Rasterwechsel, Quellüberlappung und überschrittene Ressourcenbudgets werden gezielt geprüft. Nicht aufgelöste Wandsegmente oder Öffnungen werden vor Run konkret angezeigt; eine scheinbar freie Passage darf nicht stillschweigend als gültig gelten.

### 3.2 Weitere Strahlquellen — V02-F02

| Profil | Parameter und Verhalten |
| --- | --- |
| Punktquelle, bestehend | Position, Wellenlänge, Amplitude der integrierten Anregung und Phase bleiben erhalten. |
| Linienquelle, bestehend | Endpunkte und bisherige Anregungsnormierung bleiben erhalten; die beidseitige Ausstrahlung bleibt dokumentiert. |
| Homogener Strahl, neu | Einspeisezentrum, Ausbreitungswinkel, endliche Aperturbreite, Wellenlänge, einfallende relative Feldamplitude und Phase. Gleichmäßiges Profil in der Apertur; endliche Ränder können beugen. |
| Gaußstrahl, neu | Einspeisezentrum, Ausbreitungswinkel, Taillenradius, Wellenlänge, einfallende relative Feldamplitude und Phase. Taille zunächst in der Einspeiseebene. Transversales Feldprofil `exp(-(s/w0)^2)`; `w0` ist der 1/e-Feldradius. |

- Richtungspfeil und sichtbare Apertur beziehungsweise Taillenbreite im Editor. Winkel und Breite sind direkt sowie numerisch bearbeitbar.
- Neue Strahlen werden in einer homogenen, ungedämpften Umgebung mit `n = 1` eingespeist; der vollständige numerische Einspeisestreifen muss außerhalb von Wänden, Materialgrenzen und Randdämpfung liegen. Die Beschränkung betrifft die Einspeisung, nicht den weiteren Strahlweg.
- Geplanter numerischer Ansatz: additive skalare Huygens-/TF-SF-Korrektur passend zum vorhandenen Neunpunkt-Stencil. Axiale und diagonale Kopplungen sowie der zeitliche Bezug der Einspeisung müssen gemeinsam hergeleitet werden. Der Machbarkeitsnachweis in V02-00 geht der produktiven Umsetzung voraus.
- Gegenläufige Wellen dürfen am Einspeiseort nicht überschrieben oder künstlich blockiert werden. Mehrere Quellen bleiben linear überlagerbar.
- Beim Gaußstrahl sind endliche Abschneidung und der geprüfte Bereich von `w0 / wavelength` ausdrücklich zu definieren. Eine paraxiale Referenz wird nur in ihrem geeigneten Bereich verwendet. Es wird keine exakte 3D-Gaußstrahlphysik versprochen.
- Punkt-/Linienamplituden bleiben Anregungsstärken; neue Strahlamplituden beziehen sich auf das einfallende Feld in der leeren Referenzszene. Die Oberfläche und Exporte benennen den Unterschied; Umstellen des Profils darf die Zahlenbedeutung nicht unbemerkt wechseln.

**Abnahme:** Homogene und gaußförmige Strahlen funktionieren achsparallel und schräg. Gemessen werden Ausbreitungswinkel, transversales Feldprofil, Amplitudenskalierung, Vorwärts-/Rückwärtsanteil und Verhalten einer zusätzlich einfallenden Welle. Referenzen, Beobachtungsbereiche und Grenzwerte werden vor den Abnahmeläufen festgelegt. Ohne bestandenen Richtungsnachweis gilt die Strahlfunktion als offen.

### 3.3 Weitere Linsen — V02-F03

**Neue Formen:** plankonvex, bikonkav, plankonkav und Meniskus. Die bestehende symmetrisch bikonvexe Form bleibt verfügbar. Prismen gehören nicht zum ausgewählten Umfang.

- Gemeinsame Parameter: Mittelpunkt, Rotation, Apertur, Mittendicke, zwei Oberflächenkrümmungen, Brechungsindex und Dämpfung. Planflächen erhalten einen expliziten Typ; kein JSON-`Infinity` als Radius.
- Formvorlagen setzen sinnvolle Parameter und beschränken die jeweils relevanten Eingaben. Ein Meniskus wird durch die beiden Krümmungen und die Dicke beschrieben; seine optische Wirkung wird nicht allein aus dem Namen abgeleitet.
- Vor Implementierung werden die lokale optische Achse, das Vorzeichen beider Radien sowie die Definition von Vorder-/Rückfläche mit Skizze und Beispielparametern im Modellvertrag festgehalten.
- Die Kontur entsteht aus zwei Kreisbögen beziehungsweise Planflächen und den Abschlusskanten an der Apertur. Selbstüberschneidungen, sich schneidende Flächen, unzulässige Radien und negative Dicken werden abgewiesen.
- Für neue Linsen gilt eine positive Randdicke. Die bisherige bikonvexe Linse mit ihrer vorhandenen Null-Randdicke bleibt als ausdrücklich erlaubter Kompatibilitätsfall erhalten.
- Konturerzeugung ist unabhängig von `dx`. Die Kurvenunterteilung erhält eine begrenzte geometrische Fehlertoleranz; Vorschau und Engine verwenden dieselbe Geometriebeschreibung. Qualitätswahl berücksichtigt die tatsächliche Dicke und relevante Engstellen.

**Abnahme:** Alle fünf Formen lassen sich platzieren, drehen, duplizieren, speichern und laden. Flache Flächen, Symmetrie, Dicken, Orientierung und ungültige Kombinationen werden geometrisch geprüft. Ein positiver und ein negativer Linsenfall werden mit geeigneter unabhängiger skalarer Referenz und Rasterverfeinerung verglichen; eine Strahlenoptikformel allein qualifiziert kein vollständiges Wellenfeld. Die Migration erhält die alte bikonvexe Kontur.

### 3.4 Pulsbetrieb für jede Quelle — V02-F04

Jedes der vier Quellprofile besitzt den Schalter **Continuous / Pulse**. Beim Profilwechsel bleibt die Zeitdefinition erhalten, sofern die Parameter gültig bleiben.

**Erster Umfang:** ein einzelner sinusförmiger Träger mit endlicher, glatt ein- und auslaufender Hann-Hüllkurve. Pulszüge, Chirps und frei programmierbare Zeitfunktionen folgen nicht in 0.2.

- Parameter: Trägerwellenlänge, Amplitude, Phase, Startzeit und Pulsdauer. Zeitwerte verwenden die bisherigen Projektzeiteinheiten. Eine Anzeige in Trägerperioden dient nur als zusätzliche Eingabehilfe.
- Für lokale Quellen mit `tau = t - start_time` lautet die Zeitfunktion im Pulsintervall `A * sin(2*pi*tau/wavelength + phase) * sin(pi*tau/duration)^2`; außerhalb `0 < tau < duration` ist sie null. Kontinuierliche Altquellen erhalten `start_time = 0` und die bisherige Sinusfunktion.
- Gerichtete Strahleinspeisung wendet räumlich benötigte Laufzeiten konsistent auf Träger **und** Hüllkurve an. Ein globales Abschalten aller Stützstellen zum selben Zeitpunkt darf keinen künstlich schiefen oder abgeschnittenen Puls erzeugen.
- Pulsdauer wird positiv validiert. Unterstützte kurze Pulse werden über Bandbreite und Auflösung begrenzt: Qualitätswahl berücksichtigt eine vorab definierte relevante obere Spektralgrenze, nicht nur die Trägerwellenlänge. Die Berechnung und der qualifizierte Bereich werden in V02-00 festgelegt.
- Status unterscheidet **Waiting**, **Emitting** und **Finished** anhand der Simulationszeit, bei Strahlen einschließlich der Einspeiseverzögerungen. Ein beendeter Puls beendet die Simulation nicht; das Wellenpaket läuft weiter.
- Pause/Run setzt denselben Pulszeitpunkt fort. Step wertet dieselbe Zeitfunktion aus. Reset beziehungsweise ein neuer Lauf beginnt bei `t = 0`; es gibt keinen heimlichen Neustart beim Fortsetzen.
- Messfenster bleiben explizit einstellbar. Die Oberfläche zeigt den Bezug zur Pulsstartzeit und erläutert, dass der bestehende Detektorwert der Mittelwert von `u²` im gewählten Fenster ist. Ein Fenster ohne Pulsdurchgang liefert keine automatische Aussage über Transmission oder Pulsenergie.
- Gespeicherte Referenzen und CSV-Metadaten enthalten Profil, Hüllkurve, Startzeit, Dauer und die tatsächlich verwendete Messdefinition.

**Abnahme:** Alle acht Kombinationen aus vier räumlichen Profilen und zwei Zeitmodi bestehen den durchgängigen Ablauf. Vor Beginn und nach Ende der lokalen Einspeisung ist deren Kraftbeitrag null; der vorhandene Feldzustand wird dabei nicht gelöscht. Pulsverzögerung, relative Phase zweier Quellen, Pause/Run, Step, Reset und CPU/MPS-Vergleich werden gezielt geprüft. Die Prüfung trennt das Ende der Anregung von späteren physikalischen Nachläufen.

## 4. Gemeinsame Architektur und Dateikompatibilität

### Datenmodell

- Studio: explizite Profilkennung und gemeinsame unveränderliche Zeitdefinition an `SourceObject`; neue `RasterMaskObject`-/Maskenasset-Struktur; erweiterte Linsenbeschreibung. Qt-Bilder und Gerätetensoren bleiben außerhalb des Projektmodells.
- Engine: entsprechende validierte Quellspezifikation, vorbereitete räumliche Stützstellen/Korrekturterme und gemeinsame Zeitfunktionsauswertung. Material- und Wandmasken ergänzen die Szenenvorbereitung in korrekter Reihenfolge.
- Große Maskeninhalte werden unveränderlich und gemeinsam genutzt. Pinselvorschau arbeitet auf einem lokalen Entwurf; History übernimmt erst den abgeschlossenen Strich. Gesamtspeicher für History wird zusätzlich zur bisherigen Grenze von 100 Einträgen begrenzt; Startbudget 64 MiB an tatsächlich unterschiedlichen Maskeninhalten.
- Zusätzliche temporäre Raster-, Quellen- und Importpuffer werden vor ihrer Allokation abgeschätzt. Die bisherigen 512 MiB numerischer Standardbudget und 4096 Zellen pro Achse werden durch diese Funktion nicht automatisch erhöht.
- Aufwendige Dekodierung und Szenenvorbereitung erfolgen außerhalb des GUI-Ereignisloops mit begrenzten Aufträgen. Nur vollständig vorbereitete, zur aktuellen Projektgeneration passende Ergebnisse werden übernommen. Abbruch und Projektwechsel dürfen keine veralteten Import-/Compile-Ergebnisse einblenden.

### Projektformat 2

- `.wave.json` bleibt eine einzelne, offline austauschbare Datei. Ein Asset-Verzeichnis innerhalb des JSON enthält binär gepackte, komprimierte und Base64-kodierte Masken mit Abmessungen, Kodierungsversion und Inhalts-Hash.
- Szenenobjekte und eingefrorene Referenzszenen verweisen über den Hash auf Assets. Eine später gelöschte oder übermalte Maske bleibt verfügbar, solange eine gespeicherte Referenz sie benötigt. Referenzexporte enthalten die benötigten Maskendaten beziehungsweise eine vollständige zuordenbare Szenenrepräsentation, nicht nur unauflösbare Hashes.
- Laden begrenzt Dateigröße, Abmessungen, Assetanzahl, tatsächlich dekomprimierte Länge und Gesamtspeicher vor Übernahme. Unbekannte Kodierungen, fehlende Assets und falsche Hashes werden zurückgewiesen.
- Version-1-Dateien werden im Speicher migriert: bisherige Punkt-/Linienquellen werden kontinuierlich; alte Linsen behalten die bisherige Kontur; historische Referenzmetadaten werden nicht nachträglich als 0.2-Messungen ausgegeben.
- Speichern schreibt Format 2 atomisch. Ein älterer Studio-Build kann Format 2 nicht öffnen; darauf wird beim ersten Speichern eines alten Projekts hingewiesen. Die Quelldatei wird beim bloßen Öffnen nicht verändert.
- Recovery, Beispiele, Referenzen, CSV-Szenenmetadaten und PNG-Metadaten werden auf dasselbe Versions-/Assetkonzept abgestimmt. Exporte mit eingebetteten Assets benötigen ebenfalls explizite Größenbudgets.

### Vorgesehene Änderungsorte

| Repository | Bestehende oder neue Module |
| --- | --- |
| WaveSimulator2D | `wave_sim2d/config.py`, `geometry.py`, `wave_simulation.py`; neue getrennte Module für Quellenprofile/Zeitfunktionen und Linsengeometrie, falls der Umfang dies erfordert; `measurements.py` nur bei notwendiger Metadaten-/Zeitschnittstelle. |
| WaveStudio | `domain/project.py`, `quality.py`, `resources.py`, `history.py`; neue Masken-/Assetlogik; `simulation/compiler.py` und Vorbereitung/Worker; `persistence/projects.py` und `exports.py`; eigene UI-Module für Malen, Import und Quell-/Linseneigenschaften. |
| Dokumentation und Abnahme | Engine-`docs/MODEL.md`; Studio-Vertrag, Benutzerhandbuch und Qualitätsdokumentation; gezielte Tests, physikalische Protokolle und paketierte Beispiele. |

Neue Funktionsmodule werden aus `ui/editor.py` herausgehalten, damit Malinteraktionen, Import und Eigenschaftsformulare nicht als weitere große Blöcke in derselben Klasse landen.

## 5. Arbeitspakete und Reihenfolge

Die Aufwände sind erste Größenordnungen in konzentrierten Personentagen für eine mit dem Projekt vertraute Person. Sie sind keine Terminzusage. Besonders die gerichtete Einspeisung und unabhängige Quellenreferenzen können die Schätzung verändern.

| Paket | Inhalt und überprüfbares Ergebnis | Voraussetzung | Aufwand |
| --- | --- | --- | --- |
| **V02-00 — Verträge und Physikpilot** | Quell-/Zeitmodell, Amplitudensemantik, Maskenzuordnung, Linsenvorzeichen und Migration festhalten. Kleiner CPU-Nachweis einer gerichteten Quelle im vorhandenen Stencil, auch gepulst und schräg. Qualifikationsszenen, Messmetriken, begründete Zielgrenzen, Pulsbandbreite und Ressourcenbudgets vor den Abnahmeläufen festschreiben. | Ausgangsstand 0.1 | 2–3 |
| **V02-01 — Datenmodell und Dateien** | Neue Objekte/Zeitdefinitionen, Assetverwaltung, Format 2 und Migration implementieren. Compiler-/Engine-Schnittstellen definieren. Alte Beispiele und Referenzen bleiben lesbar; neue Objekte bestehen zunächst modellseitige Roundtrips. | V02-00 | 4–6 |
| **V02-02 — Masken, Import und Malen** | Maskenrasterisierung in der Engine; PNG/JPEG-Import; Vorschau, Pinsel/Radierer, Transformation, Transaktionen und History. Ein importierter Aufbau funktioniert ohne Originaldatei. Qualitäts- und Ressourcenprüfung für Masken integriert. | V02-01 | 5–8 |
| **V02-03 — Quellen und Pulsbetrieb in der Engine** | Gemeinsame Zeitfunktionen, gerichtete homogene/Gaußprofile, additive Einspeisung, diskrete Stützstellen und Geräteübertragung implementieren. Numerische Profil-, Richtungs-, Puls- und Überlagerungsprüfungen bestehen. | V02-00, V02-01 | 4–6 |
| **V02-04 — Quellenoberfläche und Messbezug** | Vier Profile × zwei Zeitmodi im Editor; Richtung/Strahlbreite, Pulsparameter, zeitbasierter Status und Messfensterhinweise. Bandbreitenabhängige Qualitätsprüfung und vollständige Exportmetadaten. | V02-03 | 3–5 |
| **V02-05 — Linsenfamilie** | Zweiflächen-Geometrie und Vorlagen; gemeinsame Vorschau/Rasterisierung; Parametervalidierung, Migration alter Linsen, UI und Qualitätsmerkmale. Positive und negative Linsenfälle geprüft. | V02-01; Strahlreferenzen aus V02-03 für Physikabnahme | 3–5 |
| **V02-06 — Integrierte Experimente und Abnahme** | Neue paketierte Beispiele, durchgängige native Workflows, gezielte Regressionen, unabhängige Physikreferenzen sowie Ressourcen-/Bedienprüfung auf M1/8 GiB. Offene Kriterien werden ausdrücklich berichtet. | V02-02, V02-04, V02-05 | 3–5 |
| **V02-07 — Releasevorbereitung** | Handbuch/Modellgrenzen, Versionspaar und Engine-Pin, gebaute Wheels und macOS-Bundle, Offline-Prüfung, Hashes und Release Notes. | V02-06 | 3–5 |

**Gesamtschätzung:** 27–43 Personentage vor Reserve; mit etwa 20 % Reserve rund **33–52 Personentage**, entsprechend ungefähr **7–11 Arbeitswochen** bei einer Vollzeitperson. Die ursprüngliche Schätzung wird anhand des Quellenpiloten überprüft. Die [V02-00-Auswertung](../validation/V02_00_RESULTS.md) veranschlagt für die verbleibenden Pakete V02-01 bis V02-07 weiterhin 25–40 Personentage beziehungsweise 30–48 mit Reserve; gerichtete Gauß-/Aperturreferenzen und die Linsenqualifikation bleiben darin enthalten. Es ist kein zusätzlicher Personal- oder Parallelbetrieb vorausgesetzt.

**Vorgesehene Reihenfolge:** V02-00 → V02-01 → V02-02 → V02-03 → V02-04 → V02-05 → V02-06 → V02-07. V02-00 zieht das größte numerische Risiko vor, bevor die vollständige Quellenoberfläche gebaut wird. Die Maskenfunktion wird danach als erster neuer Benutzerablauf abgeschlossen.

### Meilensteine

- **M0 — belastbare Grundlage:** V02-00 abgeschlossen. Der Richtungs-/Pulspilot trägt den vorgesehenen Quellenumfang; Verträge und Prüfplan sind versioniert. Schlägt der Pilot fehl, wird die Einspeisung überarbeitet, bevor sie als Strahlquelle angeboten wird.
- **M1 — freies Gestalten:** V02-01 und V02-02 abgeschlossen. Malen, Import, Migration und selbstständige Projektdateien funktionieren durchgängig.
- **M2 — alle Quellen kontinuierlich und gepulst:** V02-03 und V02-04 abgeschlossen. Jede Profil-/Zeitkombination ist bedienbar und numerisch geprüft.
- **M3 — erweiterte Optik:** V02-05 abgeschlossen. Linsenfamilie ist integriert und mit den neuen Strahlen nutzbar.
- **M4 — Releasekandidat:** V02-06 abgeschlossen. Alle vier Funktionen, Migration, Referenzzuordnung und Zielhardwareprüfungen bestehen im festgelegten Umfang.
- **M5 — auslieferbares Paket:** V02-07 abgeschlossen. Exaktes App-/Engine-Versionspaar, Paket und Nachweise sind dokumentiert.

## 6. Prüfplan und Releasekriterien

### Gezielte Prüfungen

| ID | Prüfumfang | Nachweis |
| --- | --- | --- |
| **A02-01 Masken** | Pinsel/Radierer, Importorientierung, Transformation, Materialreihenfolge und Wandvorrang, Rasterwechsel, offene/geschlossene Spalte | Kleine deterministische Geometriefälle und ein vollständiger nativer Zeichen-/Importablauf; identische Masken liefern identische vorbereitete Arrays. |
| **A02-02 Quellen** | Homogen/Gauß, axial/schräg, Richtungsanteile, Profil, Amplitude und durchlaufende Gegenwelle | Unabhängige geeignete skalare Referenz oder Incident-Feld-Lösung; getrennte räumliche, zeitliche, Apertur- und Randempfindlichkeit. |
| **A02-03 Pulse** | Alle vier Profile, Zeitfenster/Phase, Einspeiseverzögerungen, Bandbreite, Pause/Step/Reset | Analytische Zeitfunktion und kleine Feldläufe; zwei gezielte Auflösungen, eine dritte nur bei unklarer Abweichung; identische Simulationszeit ergibt denselben Quellenstatus. |
| **A02-04 Linsen** | Fünf Formen, Dicken/Vorzeichen, Rotation, alte Kontur und ungültige Kombinationen | Geometrische Referenzfälle; positive/negative Wellenreferenz im festgelegten Bereich und gezielte Verfeinerung. |
| **A02-05 Dateien und Herkunft** | v1→v2, alle neuen Objekte, Referenzen auf alte Assets, Recovery, Originalbild entfernt, beschädigte/zu große Dateien und fehlgeschlagenes Speichern | Roundtrip-/Fehlerprüfungen und Austausch einer eigenständigen Projektdatei; bisheriger gültiger Stand bleibt bei Fehlern erhalten. |
| **A02-06 Bedienung und Ressourcen** | Größte zugelassene Masken, viele Striche, Abbruch/Projektwechsel, neue Quellen während Run/Pause, zwei Ansichten, CPU/MPS | M1 mit 8 GiB; begrenzte History und Auftragswarteschlangen, gemessene Pause-/GUI-Reaktion und Speicher. Vorhandene Interaktionsbudgets werden nicht nachträglich aufgeweicht. |
| **A02-07 Paket** | Neue Beispiele und Bilddecoder im tatsächlichen macOS-Bundle; Öffnen, Import, Run/Pause, Speichern und Export offline | Paket aus exakt benannten Wheels auf Zielsystem, möglichst zusätzlich sauberem zweiten Mac; Source- und Bundle-Checks getrennt dokumentiert. |

Neue Tests sichern numerische Verträge, Migration und konkrete Bedienrisiken. Es entstehen keine Tests für jede reversible Beschriftungs- oder Layoutänderung. Nach den betroffenen Prüfungen folgt vor dem Release einmal die gemeinsame Regression beider Repositories und der native Workflowcheck. Physikalische Qualifikation bleibt ein eigener Schritt und wird nicht aus bestandenen Softwaretests abgeleitet.

### Neue Beispiele

1. **Painted aperture:** gezeichnete beziehungsweise importierte Maske mit Beugungsaufbau.
2. **Uniform and Gaussian beam:** zwei bearbeitbare Varianten zur Strahlform und Richtung.
3. **Lens shapes:** sammelnde und zerstreuende Linsen unter kontrollierter Beleuchtung.
4. **Pulse propagation:** gepulster Gaußstrahl und gepulste Punkt-/Linienvarianten mit passenden sichtbaren Messfenstern.

Beispiele bleiben unter `src/wave_studio/data/examples/` die einzige paketierte Quelle. Sie werden so gewählt, dass sie innerhalb des unveränderten Standardbudgets sinnvoll auf der Zielhardware laufen. Sie ersetzen keine Genauigkeitsreferenz.

### Freigabe für 0.2

- V02-F01 bis V02-F04 und A02-01 bis A02-07 sind im dokumentierten Zielumfang erfüllt; alle vier Quellprofile unterstützen beide Zeitmodi.
- Alte Projekte bleiben lesbar; Referenzen und Exporte enthalten die vollständige Herkunft einschließlich Masken, Quellenzeitfunktion und tatsächlicher Diskretisierung.
- Richtungs-, Profil-, Puls- und Linsenprüfungen besitzen vorab festgelegte Metriken und Grenzwerte. Ein schöner Screenshot ersetzt keinen Nachweis; ein fehlgeschlagener neuer Pflichtfall verhindert dessen Freigabe.
- Qualitätshinweise und Ressourcenprüfung decken neue Strukturen und Pulsbandbreite ab. Ein verfeinertes Simulationsgitter wird nicht als Reparatur einer zu groben Bildmaske dargestellt.
- Produktionspaket, CPU/MPS-Prüfung, neue Bedienabläufe und englische Hilfetexte sind für das festgelegte Zielsystem nachgewiesen. Das Ziel dieses Plans ist zunächst das vorhandene macOS-Apple-Silicon-Paket; Windows/Linux werden dadurch nicht zusätzlich zugesagt.
- Bekannte 0.1-Befunde aus MAC-01 bis MAC-06 bleiben im offenen Tracker sichtbar. Direkt durch neue Funktionen betroffene Fehler werden im jeweiligen Paket behoben. Die alten Genauigkeits-, Barrierefreiheits- und Distributionsnachweise gelten nicht automatisch für 0.2; ihr konkreter Stand wird in den Release Notes angegeben.
- App-Version wird im Verlauf `0.2.0.devN`, abschließend `0.2.0`; das konkrete unabhängig versionierte Engine-Paket wird exakt gepinnt. Der Versionswechsel erfolgt erst mit Implementierung, nicht durch diesen Plan.

## 7. Risiken und vorgesehene Behandlung

| Risiko | Behandlung im Plan |
| --- | --- |
| Gerichtete Einspeisung funktioniert nur für einen Winkel oder nur kontinuierlich. | Früher Pilot mit schrägem Puls; gemeinsame räumlich-zeitliche Herleitung; eigene Richtungs- und Rückwellenmessung als Pflichtkriterium. |
| Kurze Pulse werden mit der Trägerwellenlänge zu grob diskretisiert. | Bandbreitenbezug in der Qualitätswahl, vorab begrenzter unterstützter Bereich und gezielte Zeit-/Raumverfeinerung. |
| Bildauflösung, Solvergitter und Anzeige werden verwechselt. | Feste Maskenpixel in Projektlängen, explizite Importvorschau und getrennte Struktur-/Gitterhinweise. |
| Masken vervielfachen Speicher in History und Referenzen. | Unveränderliche Assets mit Inhalts-Hash, gemeinsame Nutzung, eigene History-/Dekodierbudgets und Lebensdauer über alle Referenzen. |
| Allgemeine Linsengeometrie verändert alte Aufbauten. | Expliziter Kompatibilitätsfall mit alter Kontur, Roundtrip und Vergleich der vorbereiteten Materialfelder. |
| Bestehende unabhängige Linsen-/Quellenreferenzen sind noch nicht vollständig qualifiziert. | In V02-00 Referenzeignung prüfen; betroffene Nachweise verbessern oder eine eigenständige begrenzte Referenz begründen. Referenzarbeit als Teil der Pakete einplanen, Grenzwerte nicht nach Sichtung der Ergebnisse lockern. |

## 8. Technische Quellen für die Ausarbeitung

Die folgenden Primärdokumentationen dienen als Ausgangspunkt; ihre elektromagnetischen Modelle werden nicht ungeprüft auf die skalare Engine übertragen:

- Die [Meep-FAQ zu Quellen](https://meep.readthedocs.io/en/master/FAQ/) unterscheidet unter anderem zwischen planarer Anregung und gerichteter Einspeisung. Das begründet die gesonderte Richtungsprüfung, legt aber keine Implementierung für unseren Neunpunkt-Solver fest.
- Die [Meep-Quellendokumentation](https://meep.readthedocs.io/en/master/Python_User_Interface/#gaussianbeam2dsource) beschreibt eigene 2D-Gaußstrahlquellen. Für Studio müssen Referenz und Geltungsbereich zum skalaren 2D-Modell passen.
- [Qt QImageReader](https://doc.qt.io/qt-6/qimagereader.html) bietet Größenabfrage, Orientierungstransformation und Allokationsgrenzen. Diese werden mit eigenen Datei-/Pixelgrenzen kombiniert; neue APIs außerhalb der tatsächlich paketierten Qt-Version werden nicht vorausgesetzt.

**Erster Umsetzungsschritt:** V02-00 mit versioniertem Quellen-/Masken-/Linsenvertrag und einem kleinen, unabhängig prüfbaren gerichteten Pulspiloten. Danach folgen Datenmodell und Projektformat, bevor neue Editorwerkzeuge produktiv Daten erzeugen.

## Umsetzungsstand V02-06 — 20. Oktober 2026

V02-06 implementiert die integrierten Experimente und führt die vorgesehenen
Prüfungen im dokumentierten Source-/M1-Umfang zusammen. Ergebnis und einzelne
A02-01–07-Status: [V02_06_RESULTS.md](../validation/V02_06_RESULTS.md).
Die unveränderte Engine wird über vollständige Hash-Identität zu V02-05 und
Komponenten-/Äquivalenznachweise zu V02-03 an die aufbewahrten unabhängigen
Feldstudien gebunden. Das ist keine neue numerische Messung.
Die bestehenden Genauigkeitsfehler bleiben Freigabehürden; M4 wird durch die
Implementierung allein nicht erreicht. Menschliche VoiceOver-/Bedienabnahme
und die tatsächlichen Wheel-/Bundle-/Offline-Prüfungen bleiben gesondert offen.
