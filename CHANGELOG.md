# Changelog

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
