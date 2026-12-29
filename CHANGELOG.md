# Changelog

## 0.9.0

**English**

- The cause is now derived from how fast the inside warms up *and* cools down. Less food inside or a warmer room is no longer mistaken for a leaking door seal.
- New possible causes: "Ice or low refrigerant" and "Cause not clear"
- Nothing is measured until the inside has settled after a door opening, the longer it was open the later, and shorter pauses are enough
- The appliance learns by itself how much the room temperature affects it, for each thermostat setting
- New sensor "Long-term trend", which compares with the year before, and optional sensors for the cooling speed
- Everything learned is kept

**Deutsch**

- Die Ursache ergibt sich jetzt daraus, wie schnell es innen warm *und* kalt wird. Weniger Inhalt oder ein wärmerer Raum gilt nicht mehr als undichte Türdichtung.
- Neue mögliche Ursachen: „Eis oder Kältemittelmangel“ und „Ursache nicht eindeutig“
- Nach einer Türöffnung wird erst gemessen, wenn sich die Temperatur beruhigt hat, je länger offen, desto später, und kürzere Laufpausen reichen aus
- Das Gerät lernt selbst, wie stark die Raumtemperatur wirkt, für jede Reglerstellung
- Neuer Sensor „Langzeittrend“, der mit dem Vorjahr vergleicht, und optionale Sensoren für die Abkühlung
- Alles Gelernte bleibt erhalten

## 0.8.1

**English**

- Card: the door line is easier to read, with the state on the left and the openings and total time of the day on the right

**Deutsch**

- Karte: Die Türzeile ist übersichtlicher, links der Zustand, rechts Öffnungen und gesamte Offenzeit des Tages

## 0.8.0

**English**

- Mini card: one row with the condition, a tap opens the full card as a pop-up
- Fixed a crash with a very high room correction in a cold room
- Days without a reliable meter reading no longer count, and another meter is no longer compared with the old one
- The last minutes before a restart are saved
- No repeated messages if the consumption is close to a limit, but a new one if defrosting did not help
- An open door message ends even if the contact of the other door has failed
- A temperature sensor that has been silent for 12 hours is reported
- The setup prevents door openings from being counted twice
- Names of phones are removed from the diagnostics

**Deutsch**

- Mini-Karte: eine Zeile mit dem Zustand, ein Tipp öffnet die große Karte als Pop-up
- Absturz bei sehr hoher Raumkorrektur in einem kalten Raum behoben
- Tage ohne verlässlichen Zählerstand zählen nicht mehr, und ein anderer Zähler wird nicht mehr mit dem alten verglichen
- Die letzten Minuten vor einem Neustart werden gespeichert
- Keine wiederholten Meldungen, wenn der Verbrauch nahe an einer Grenze liegt, aber eine neue, wenn Abtauen nicht geholfen hat
- Die Meldung zur offenen Tür endet auch, wenn der Kontakt der anderen Tür ausgefallen ist
- Ein Temperatursensor, der 12 Stunden schweigt, wird gemeldet
- Die Einrichtung verhindert, dass Türöffnungen doppelt gezählt werden
- Namen von Handys werden aus der Diagnosedatei entfernt

## 0.7.0

**English**

- Dashboard card with condition, energy, temperatures, compressor and door. It comes with the integration and keeps its size in every state.
- Clearer terms: "normal" instead of "reference", "Learn again" instead of "New reference", conditions as plain sentences
- The states used in automations (for example `warning`) stay the same
- Learned data is kept when updating, now checked by an automatic test with data from an old version

**Deutsch**

- Dashboard-Karte mit Zustand, Energie, Temperaturen, Kompressor und Tür. Sie gehört zur Integration und bleibt in jedem Zustand gleich groß.
- Klarere Begriffe: „normal“ statt „Referenz“, „Neu lernen“ statt „Neue Referenz“, Zustände in Klartext
- Die Zustände für Automationen (zum Beispiel `warning`) bleiben gleich
- Lerndaten bleiben bei Updates erhalten, das prüft jetzt ein automatischer Test mit Daten einer alten Version

## 0.6.0

**English**

- Message if a sensor is not reachable for longer than 60 minutes, adjustable and can be turned off
- A running message stays if the sensor fails, until there is a good value again
- Energy used during an outage of the meter is no longer lost
- The labels of the messages in the options no longer depend on the cache of the app
- Optional sensors are marked as optional in the setup

**Deutsch**

- Meldung, wenn ein Sensor länger als 60 Minuten nicht erreichbar ist, einstellbar und abschaltbar
- Eine laufende Meldung bleibt bei einem Sensorausfall bestehen, bis wieder ein guter Wert da ist
- Der Verbrauch während eines Ausfalls des Zählers geht nicht mehr verloren
- Die Bezeichnungen der Meldungen in den Optionen hängen nicht mehr vom Zwischenspeicher der App ab
- Optionale Sensoren sind bei der Einrichtung als optional gekennzeichnet

## 0.5.0

**English**

- First, preliminary assessment after about 12 days instead of 3 weeks
- Skips days on which the room sensor was probably moved
- A preliminary reference is discarded when defrosting

**Deutsch**

- Erste, vorläufige Bewertung schon nach etwa 12 Tagen statt 3 Wochen
- Überspringt Tage, an denen der Raumsensor vermutlich woanders lag
- Eine vorläufige Referenz wird beim Abtauen verworfen

## 0.4.0

**English**

- Messages for a door that stays open and for a fridge or freezer that is too warm, with adjustable limits
- Choose which messages you want
- Measures how long the door is open and uses it for the possible cause
- Days with a very long open door are not used as a reference
- Defrosting is only detected after one hour above 0 °C

**Deutsch**

- Meldungen für eine offene Tür und ein zu warmes Kühl- oder Eisfach, mit einstellbaren Grenzen
- Auswählbar, welche Meldungen kommen
- Misst, wie lange die Tür offen ist, und nutzt das für den Verdacht
- Tage mit sehr lange geöffneter Tür kommen nicht in die Referenz
- Abtauen wird erst nach einer Stunde über 0 °C erkannt

## 0.3.0

- Supports a shared door contact / Unterstützt einen gemeinsamen Türkontakt

## 0.2.2

- Ignores impossible sensor values and unknown units / Ignoriert unmögliche Messwerte und unbekannte Einheiten

## 0.2.1

**English**

- Adds a logo, also for dark mode
- Shows a repair notice if a chosen sensor was deleted
- Follows the current developer guidelines of Home Assistant: Probatio, categories, strict types and tests for setup and entities
- Requires Home Assistant 2026.9

**Deutsch**

- Logo ergänzt, auch für den dunklen Modus
- Reparaturhinweis, wenn ein ausgewählter Sensor gelöscht wurde
- An die aktuellen Entwickler-Vorgaben von Home Assistant angepasst: Probatio, Kategorien, strenge Typen und Tests für Einrichtung und Entitäten
- Benötigt Home Assistant 2026.9

## 0.2.0

**English**

- Detects a changed thermostat by itself. The thermostat level and the fast cooling switch are gone.
- Detects defrosting and skips these days
- Improves the reference by itself, but never makes it worse
- New conditions: *Better than reference* and the cause *Cools poorly*
- Learning starts by itself

**Deutsch**

- Erkennt einen verstellten Regler selbst. Stufenauswahl und Schalter für Schnellkühlen entfallen.
- Erkennt das Abtauen und lässt diese Tage aus
- Verbessert die Referenz selbst, verschlechtert sie aber nie
- Neu: Zustand *Besser als Referenz* und Verdacht *Kühlt schlecht*
- Das Lernen startet von selbst

## 0.1.0

- First test version / Erste Testversion
