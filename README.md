<img src="custom_components/fridge_health/brand/icon.png" alt="Fridge Health" width="96">

# Fridge Health

**[English](#english) | [Deutsch](#deutsch)**

> [!IMPORTANT]
> **This project is entirely AI-generated.** All code, tests, translations, images and this documentation were written by an AI (Claude by Anthropic).
>
> **Dieses Projekt ist vollständig KI-generiert.** Der gesamte Code, die Tests, die Übersetzungen, die Bilder und diese Dokumentation stammen von einer KI (Claude von Anthropic).

---

## English

A Home Assistant integration that detects **slow degradation** of fridges and freezers, for example a leaking door seal, ice build-up or a dirty condenser.

It only calculates with sensors you already have. It never switches anything, works locally and needs no cloud.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/eXrshock/ha-fridge-health/main/docs/images/card-en-dark.png">
  <img src="https://raw.githubusercontent.com/eXrshock/ha-fridge-health/main/docs/images/card-en-light.png" alt="Dashboard card in four states: still learning, everything is fine, uses more energy, please check" width="720">
</picture>

*The included dashboard card with example values*

**What you get**

- An assessment of whether the appliance uses more energy than normal, corrected for the room temperature, with a possible cause
- Messages on your phone if a door stays open, a compartment is too warm or a sensor fails
- A large and a small dashboard card, plus sensors for your own automations
- It learns by itself. A changed thermostat and defrosting are detected and cause no false alarm.

### How it works

1. **Collect:** During the day it adds up consumption, compressor runtime, starts, door openings and room temperature. It also measures how fast the inside warms up while the compressor is off and cools down while it is running.
2. **Learn:** Learning starts by itself. After 7 valid days there is a preliminary normal value, after 14 the final one.
3. **Compare:** After about 12 days there is a preliminary assessment, after 3 weeks the full one. Every night the last 7 valid days are compared with the normal value and corrected for the room temperature.

By itself, the normal value **only ever gets better, never worse**. Otherwise slow wear would be learned as normal.

### What it detects by itself

| Consumption and runtime | Inside | Meaning |
|---|---|---|
| rise | colder | Thermostat turned up. This setting gets its own normal value. |
| rise | same | Wear: *Uses more energy* or *Please check* |
| rise | warmer | Cools poorly: *Please check* |
| fall | warmer | Thermostat turned down. This setting gets its own normal value. |
| fall | same | Improved, for example defrosted. After 14 stable days this becomes the new normal value. |

- A changed thermostat is confirmed after 3 days. Small steps can go unnoticed.
- Single days, for example with fast cooling, and days with missing data are skipped.
- Defrosting is detected when the freezer stays above 0 °C for an hour. That day and the next are skipped.
- Loading food causes no false alarm: single days do not count in the comparison, and days on which the door was open for a very long time are not used for the normal value.
- A better normal value is only used if fewer door openings, a warmer inside or a different room temperature do not explain the lower consumption.

| Condition | Meaning |
|---|---|
| Still learning (`learning`) | About 12 days, or 5 days after defrosting with a final normal value |
| Everything is fine (`good`) | Consumption is close to normal |
| Uses less than normal (`better`) | 10 % or more below normal |
| Uses more energy (`notice`) | 15 % or more above normal. While the assessment is preliminary, no message is sent. |
| Please check (`warning`) | 30 % or more above normal, or it cools poorly |
| Room too warm or too cold to compare (`room_out_of_range`) | Room differs by more than 3 °C from the learning phase, no assessment |

### Immediate messages

| Message | Default |
|---|---|
| Door is open | after 5 minutes |
| Fridge too warm | above 10 °C for 60 minutes |
| Freezer too warm | above -10 °C for 60 minutes |
| Sensor not reachable | for 60 minutes |

Choose the phones, the messages and the limits in the options. Every message can be turned off. It disappears when the door is closed or the temperature is fine again. If the sensor fails in the meantime, the message stays until there is a good value. Each of them is also available as a binary sensor.

**Messages about wear** come at most once: when the consumption reaches the notice, and again when it reaches the warning. They only start over when the consumption is clearly normal again, after defrosting or after a changed thermostat.

### Possible causes

| Possible cause | Derived from |
|---|---|
| Door is opened more often or longer | 30 % more openings, or open 50 % longer |
| Fridge or freezer door seal | Only that compartment warms up at least 20 % faster, and it does not cool down faster as well |
| Ice or dirty condenser | It warms up as usual, but cools down more slowly, or the compressor needs more power |
| Ice or low refrigerant | Like above, but the running compressor also needs less power |
| Cause not clear | None of these patterns fits, for example because there is much less food inside than usual |
| Cools poorly | Longer runtime, but warmer inside |

The possible cause is a hint, not a diagnosis. Without inside temperatures, it can only tell apart the door and everything else.

**Why both speeds?** With less food inside, a compartment warms up faster *and* cools down faster. That is no fault. A leaking seal only lets it warm up faster. Ice, dust or a lack of refrigerant only makes it cool down more slowly. Differences in the room temperature are taken into account, and nothing is measured until the inside has settled after a door opening: 30 minutes, plus 15 minutes for each minute the door was open, at most 4 hours.

### Requirements

- Home Assistant 2026.9 or newer
- A plug that measures power (W) and energy (kWh, a meter that only counts up)
- A temperature sensor in the room
- Recommended: temperature sensors in the fridge and freezer and a door contact. One contact for both doors is enough. Without them, a changed thermostat, defrosting, a better normal value and the cause cannot be detected.

The compressor must switch on and off. Appliances with an inverter compressor that runs almost all the time are not a good fit.

### Installation with HACS

1. Add `https://github.com/eXrshock/ha-fridge-health` as a custom repository of the type *Integration*.
2. Download *Fridge Health* and restart Home Assistant.
3. Add the integration *Fridge Health* under *Devices & services* and choose your sensors.

| Field | Required | Sensor |
|---|---|---|
| Power sensor | yes | Power (W) of the plug the appliance is connected to |
| Energy meter | yes | Meter (kWh) of the same plug that only counts up, no daily meter |
| Room temperature | yes | Close to the appliance, always in the same place |
| Fridge / freezer temperature | no | Needed for a changed thermostat, defrosting and *too warm* |
| Fridge / freezer door contact | no | One contact for each door |
| One contact for both doors | no | Only if a single contact reacts to both doors, instead of the two above |

The sensors can be changed later with *Reconfigure*. Everything learned is kept.

**Updating:** Install the update in HACS, restart Home Assistant and reload the browser or app. Everything learned is kept.

### Getting started

1. Defrost the freezer, clean the condenser and check the door seals. It should learn the appliance in good condition.
2. Set up the integration. It learns by itself.
3. Choose the phones for notifications in the options.

The button *Learn again* discards everything learned and is only needed in special cases, for example for a new appliance or a new location. Limits and the power threshold of the compressor can be changed in the options.

### Options

| Option | Default | Meaning |
|---|---|---|
| Notify | none | Phones that get messages |
| Messages | all | Wear, information, open door, too warm, sensor not reachable |
| Door open for longer than | 5 min | Time until the message |
| Fridge / freezer too warm above | 10 °C / -10 °C | Limits for the message |
| Too warm for longer than | 60 min | Prevents messages while loading food |
| Sensor not reachable for longer than | 60 min | Time until the message |
| Notice / warning for extra consumption from | 15 % / 30 % | Compared with normal |
| Compressor is running above | 30 W | Power threshold |
| Correction per degree | 9 % | Expected extra consumption in a warmer room. Only the starting value, see below. |

### Entities

| Entity | Meaning |
|---|---|
| Condition, possible cause, extra consumption | Result of the comparison |
| Normal energy per day, learning progress, not final yet | State of the learning |
| Energy, runtime and compressor starts today | Running totals of the day |
| Door openings and door open today | Only with a door contact |
| Fridge / freezer warming | How fast it warms up while the compressor is off, only with an inside temperature |
| Fridge / freezer cooling | How fast it cools down while the compressor is running, disabled at first |
| Long-term trend | Change compared with a year ago, or with the first weeks known. Appears after four to five months. |
| Compressor | Whether it is running |
| Problem | On for *Uses more energy* and *Please check* |
| Door open too long, fridge / freezer too warm, sensor not reachable | On while the message applies |
| Learn again | Button that discards everything learned |

### Dashboard card

The card comes with the integration, no extra resource is needed.

1. After installing or updating, restart Home Assistant and wait until it has started completely.
2. Reload the browser, or close the app completely and open it again.
3. Edit a dashboard, add a card, open the tab *By card* and search for *fridge*.
4. Choose *Fridge Health* or *Fridge Health Mini* and then your appliance.

If the card is missing, the browser or app is still showing the old page. Reload it once more.

It shows the condition, how much more or less energy the appliance uses than normal, temperatures, energy, compressor runtime and the door. Tap a value to see its history. Values without a sensor are left out.

| Color | Meaning |
|---|---|
| Blue | Still learning |
| Green | Everything is fine, or uses less than normal |
| Yellow | Uses more energy, or a sensor is unavailable |
| Red | Please check: uses much more energy, cools poorly, too warm or door open too long |
| Gray | No comparison possible, room too warm or too cold |

```yaml
type: custom:fridge-health-card
device: DEVICE_ID
title: Fridge # optional
```

**Mini card**

It takes only one row and also fits in half the width. A tap opens the full card as a pop-up. The type is `custom:fridge-health-mini-card`, the options are the same.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/eXrshock/ha-fridge-health/main/docs/images/mini-en-dark.png">
  <img src="https://raw.githubusercontent.com/eXrshock/ha-fridge-health/main/docs/images/mini-en-light.png" alt="Mini card in four states" width="360">
</picture>

### Example automation

```yaml
triggers:
  - trigger: state
    entity_id: sensor.fridge_condition
    to: warning
actions:
  - action: persistent_notification.create
    data:
      message: "Fridge: {{ state_translated('sensor.fridge_possible_cause') }}"
```

### Good to know

- Values are updated when a sensor changes and once a minute. The assessment runs once a day after midnight.
- All data is stored in Home Assistant and does not depend on the recorder. Updates keep everything learned.
- If the condition stays on *Still learning*, the plug, the meter or the room sensor was probably unavailable for more than 10 % of the day. The diagnostics file lists every day and whether it was valid.
- A day with an impossible step of the meter (more than 5 kWh at once) does not count.
- If a chosen sensor is deleted, Home Assistant shows a repair notice.
- The influence of the room temperature starts at 9 % per °C. After 20 days, the appliance learns its own value for each thermostat setting, at most 4 points higher or lower. The value in use is the attribute `room_influence` of the condition.

### Known limitations

- Appliances with an inverter compressor or with automatic defrosting (No Frost) are not a good fit. The heater is counted as compressor runtime.
- The messages need Home Assistant, the network and the phone to work. During a power cut there is no message.
- A temperature sensor that has not reported for 12 hours, for example with an empty battery, counts as not reachable.
- The diagnostics file contains the daily door openings and the names of your entities. Look at it before you share it. The names of your phones are removed.

### Removal

Delete the entry of *Fridge Health* under *Devices & services*. This also deletes the collected data. Then remove the integration in HACS and restart Home Assistant.

### Disclaimer

Use at your own risk. The software is provided without any warranty, and the author is not liable for damage such as spoiled food, defective appliances or energy costs, as far as the law allows. The messages are only hints and can be wrong or missing.

**This integration is not a safety device.** Its messages do not replace a separate temperature alarm for food or medicine, nor an inspection by a professional. This is a private project without any connection to appliance manufacturers, Home Assistant or Anthropic.

### License

[MIT](LICENSE)

---

## Deutsch

Eine Home-Assistant-Integration, die **schleichenden Verschleiß** an Kühl- und Gefriergeräten erkennt, zum Beispiel eine undichte Türdichtung, Vereisung oder einen verschmutzten Kühlkörper.

Sie rechnet nur mit Sensoren, die du schon hast. Sie schaltet nichts, arbeitet lokal und benötigt keine Cloud.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/eXrshock/ha-fridge-health/main/docs/images/card-de-dark.png">
  <img src="https://raw.githubusercontent.com/eXrshock/ha-fridge-health/main/docs/images/card-de-light.png" alt="Dashboard-Karte in vier Zuständen: lernt noch, alles in Ordnung, benötigt mehr Energie, bitte prüfen" width="720">
</picture>

*Die mitgelieferte Dashboard-Karte mit Beispielwerten*

**Was du bekommst**

- Eine Bewertung, ob das Gerät mehr Energie benötigt als normal, bereinigt um die Raumtemperatur, mit möglicher Ursache
- Meldungen aufs Handy, wenn eine Tür offen bleibt, ein Fach zu warm wird oder ein Sensor ausfällt
- Eine große und eine kleine Dashboard-Karte und Sensoren für eigene Automationen
- Sie lernt von selbst. Ein verstellter Regler und Abtauen werden erkannt und lösen keinen Fehlalarm aus.

### So funktioniert es

1. **Sammeln:** Tagsüber werden Verbrauch, Laufzeit des Kompressors, Starts, Türöffnungen und Raumtemperatur erfasst. Gemessen wird auch, wie schnell es innen warm wird, solange der Kompressor steht, und wie schnell es kalt wird, solange er läuft.
2. **Lernen:** Das Lernen startet von selbst. Nach 7 gültigen Tagen gibt es einen vorläufigen Normalwert, nach 14 den endgültigen.
3. **Vergleichen:** Nach etwa 12 Tagen gibt es eine vorläufige Bewertung, nach 3 Wochen die volle. Jede Nacht werden die letzten 7 gültigen Tage mit dem Normalwert verglichen. Die Raumtemperatur wird dabei herausgerechnet.

Von selbst wird der Normalwert **nur besser, nie schlechter**. Sonst würde schleichender Verschleiß als normal gelernt.

### Was sie selbst erkennt

| Verbrauch und Laufzeit | Innen | Bedeutung |
|---|---|---|
| steigen | kälter | Regler höher gestellt. Diese Einstellung bekommt einen eigenen Normalwert. |
| steigen | gleich | Verschleiß: *Benötigt mehr Energie* oder *Bitte prüfen* |
| steigen | wärmer | Kühlt schlecht: *Bitte prüfen* |
| sinken | wärmer | Regler niedriger gestellt. Diese Einstellung bekommt einen eigenen Normalwert. |
| sinken | gleich | Besser geworden, zum Beispiel abgetaut. Nach 14 stabilen Tagen wird das der neue Normalwert. |

- Ein verstellter Regler gilt nach 3 Tagen als sicher. Kleine Schritte können unbemerkt bleiben.
- Einzelne Tage, zum Beispiel mit Schnellkühlen, und Tage mit fehlenden Daten zählen nicht.
- Abtauen wird erkannt, wenn das Eisfach eine Stunde lang über 0 °C bleibt. Dieser und der nächste Tag zählen nicht.
- Einräumen löst keinen Fehlalarm aus: Einzelne Tage zählen im Vergleich nicht, und Tage mit sehr lange geöffneter Tür zählen nicht für den Normalwert.
- Ein besserer Normalwert gilt nur, wenn weniger Türöffnungen, höhere Innentemperaturen oder eine andere Raumtemperatur den geringeren Verbrauch nicht erklären.

| Zustand | Bedeutung |
|---|---|
| Lernt noch (`learning`) | Etwa 12 Tage, nach dem Abtauen mit endgültigem Normalwert 5 Tage |
| Alles in Ordnung (`good`) | Verbrauch liegt nahe am Normalwert |
| Sparsamer als normal (`better`) | Mindestens 10 % unter dem Normalwert |
| Benötigt mehr Energie (`notice`) | Mindestens 15 % über dem Normalwert. Solange die Bewertung vorläufig ist, kommt keine Meldung. |
| Bitte prüfen (`warning`) | Mindestens 30 % über dem Normalwert, oder das Gerät kühlt schlecht |
| Raum zu warm oder zu kalt zum Vergleichen (`room_out_of_range`) | Raum weicht um mehr als 3 °C von der Lernzeit ab, keine Bewertung |

### Sofort-Meldungen

| Meldung | Voreinstellung |
|---|---|
| Tür steht offen | nach 5 Minuten |
| Kühlfach zu warm | über 10 °C für 60 Minuten |
| Eisfach zu warm | über -10 °C für 60 Minuten |
| Sensor nicht erreichbar | für 60 Minuten |

Handys, Meldungen und Grenzwerte werden in den Optionen ausgewählt. Jede Meldung lässt sich abschalten. Sie verschwindet, wenn die Tür zu ist oder die Temperatur wieder stimmt. Fällt der Sensor zwischendurch aus, bleibt sie, bis wieder ein guter Wert da ist. Jede davon gibt es auch als Binärsensor.

**Meldungen zum Verschleiß** kommen höchstens einmal: wenn der Verbrauch den Hinweis erreicht, und noch einmal bei der Warnung. Sie beginnen erst von vorn, wenn der Verbrauch wieder deutlich normal ist, nach dem Abtauen oder nach einem verstellten Regler.

### Mögliche Ursachen

| Mögliche Ursache | Abgeleitet aus |
|---|---|
| Tür wird öfter oder länger geöffnet | 30 % mehr Öffnungen oder 50 % länger offen |
| Dichtung Kühlfach oder Eisfach | Nur dieses Fach wird mindestens 20 % schneller warm und kühlt nicht zugleich schneller ab |
| Eis oder Kühlkörper verschmutzt | Es wird normal warm, kühlt aber langsamer ab, oder der Kompressor benötigt mehr Leistung |
| Eis oder Kältemittelmangel | Wie darüber, aber der laufende Kompressor benötigt zugleich weniger Leistung |
| Ursache nicht eindeutig | Keines dieser Muster passt, zum Beispiel weil viel weniger Inhalt als sonst im Gerät ist |
| Kühlt schlecht | Längere Laufzeit, aber innen wärmer |

Die mögliche Ursache ist ein Hinweis, keine Diagnose. Ohne Innentemperaturen lässt sich nur die Tür von allem anderen unterscheiden.

**Warum beide Geschwindigkeiten?** Mit weniger Inhalt wird ein Fach schneller warm *und* schneller kalt. Das ist kein Defekt. Bei einer undichten Dichtung wird es nur schneller warm. Bei Eis, Staub oder fehlendem Kältemittel kühlt es nur langsamer ab. Unterschiede der Raumtemperatur werden berücksichtigt, und nach einer Türöffnung wird erst wieder gemessen, wenn sich die Temperatur beruhigt hat: nach 30 Minuten, plus 15 Minuten je Minute offener Tür, höchstens 4 Stunden.

### Voraussetzungen

- Home Assistant 2026.9 oder neuer
- Eine Steckdose, die Leistung (W) und Energie (kWh, fortlaufender Zähler) misst
- Ein Temperatursensor im Raum
- Empfohlen: Temperatursensoren in Kühlfach und Eisfach und ein Türkontakt. Ein Kontakt für beide Türen reicht. Ohne sie lassen sich ein verstellter Regler, das Abtauen, ein besserer Normalwert und die Ursache nicht erkennen.

Der Kompressor muss sich ein- und ausschalten. Für Geräte mit Inverter-Kompressor, der fast ständig läuft, ist die Integration nicht gut geeignet.

### Installation mit HACS

1. `https://github.com/eXrshock/ha-fridge-health` als benutzerdefiniertes Repository vom Typ *Integration* hinzufügen.
2. *Fridge Health* herunterladen und Home Assistant neu starten.
3. Die Integration *Fridge Health* unter *Geräte & Dienste* hinzufügen und die Sensoren auswählen.

| Feld | Pflicht | Sensor |
|---|---|---|
| Leistungssensor | ja | Leistung (W) der Steckdose, an der das Gerät hängt |
| Energiezähler | ja | Fortlaufender Zähler (kWh) derselben Steckdose, kein Tageszähler |
| Raumtemperatur | ja | In der Nähe des Geräts, immer am selben Platz |
| Temperatur Kühlfach / Eisfach | nein | Nötig für verstellten Regler, Abtauen und *zu warm* |
| Türkontakt Kühlfach / Eisfach | nein | Ein Kontakt je Tür |
| Türkontakt für beide Türen | nein | Nur wenn ein einziger Kontakt auf beide Türen reagiert, statt der beiden darüber |

Die Sensoren lassen sich später über *Neu konfigurieren* ändern. Alles Gelernte bleibt erhalten.

**Aktualisieren:** Update in HACS installieren, Home Assistant neu starten und Browser oder App neu laden. Alles Gelernte bleibt erhalten.

### Erste Schritte

1. Eisfach abtauen, Kühlkörper reinigen und Türdichtungen prüfen. Es soll in gutem Zustand gelernt werden.
2. Integration einrichten. Sie lernt von selbst.
3. In den Optionen die Handys für Benachrichtigungen auswählen.

Der Knopf *Neu lernen* verwirft alles Gelernte und ist nur in Sonderfällen nötig, zum Beispiel bei einem neuen Gerät oder Standort. Grenzwerte und die Leistungsschwelle des Kompressors lassen sich in den Optionen ändern.

### Optionen

| Option | Voreinstellung | Bedeutung |
|---|---|---|
| Benachrichtigen | keine | Handys, die Meldungen bekommen |
| Meldungen | alle | Verschleiß, Infos, offene Tür, zu warm, Sensor nicht erreichbar |
| Tür offen länger als | 5 min | Zeit bis zur Meldung |
| Kühlfach / Eisfach zu warm ab | 10 °C / -10 °C | Grenzen für die Meldung |
| Zu warm länger als | 60 min | Verhindert Meldungen beim Einräumen |
| Sensor nicht erreichbar länger als | 60 min | Zeit bis zur Meldung |
| Hinweis / Warnung bei Mehrverbrauch ab | 15 % / 30 % | Verglichen mit dem Normalwert |
| Kompressor läuft ab | 30 W | Leistungsschwelle |
| Korrektur je Grad | 9 % | Erwarteter Mehrverbrauch in einem wärmeren Raum. Nur der Startwert, siehe unten. |

### Entitäten

| Entität | Bedeutung |
|---|---|
| Zustand, mögliche Ursache, Mehrverbrauch | Ergebnis des Vergleichs |
| Normale Energie pro Tag, Lernfortschritt, noch nicht endgültig | Stand des Lernens |
| Energie, Laufzeit und Kompressorstarts heute | Laufende Tageswerte |
| Türöffnungen und Tür offen heute | Nur mit Türkontakt |
| Erwärmung Kühlfach / Eisfach | Wie schnell es in den Laufpausen warm wird, nur mit Innentemperatur |
| Abkühlung Kühlfach / Eisfach | Wie schnell es kalt wird, während der Kompressor läuft, anfangs deaktiviert |
| Langzeittrend | Änderung gegenüber dem Vorjahr oder den ersten bekannten Wochen. Erscheint nach vier bis fünf Monaten. |
| Kompressor | Ob er gerade läuft |
| Problem | An bei *Benötigt mehr Energie* und *Bitte prüfen* |
| Tür zu lange offen, Kühlfach / Eisfach zu warm, Sensor nicht erreichbar | An, solange die Meldung gilt |
| Neu lernen | Knopf, der alles Gelernte verwirft |

### Dashboard-Karte

Die Karte gehört zur Integration, eine zusätzliche Ressource ist nicht nötig.

1. Nach der Installation oder einem Update Home Assistant neu starten und warten, bis es vollständig gestartet ist.
2. Den Browser neu laden oder die App ganz beenden und neu öffnen.
3. Dashboard bearbeiten, Karte hinzufügen, den Reiter *Nach Karte* öffnen und nach *fridge* suchen.
4. *Fridge Health* oder *Fridge Health Mini* und dann das Gerät auswählen.

Fehlt die Karte, zeigt der Browser oder die App noch die alte Seite. Dann noch einmal neu laden.

Sie zeigt den Zustand, wie viel mehr oder weniger Energie das Gerät benötigt als normal, Temperaturen, Energie, Laufzeit des Kompressors und die Tür. Ein Tipp auf einen Wert öffnet seinen Verlauf. Werte ohne Sensor fallen weg.

| Farbe | Bedeutung |
|---|---|
| Blau | Lernt noch |
| Grün | Alles in Ordnung oder sparsamer als normal |
| Gelb | Benötigt mehr Energie oder ein Sensor ist nicht verfügbar |
| Rot | Bitte prüfen: benötigt viel mehr Energie, kühlt schlecht, zu warm oder Tür zu lange offen |
| Grau | Kein Vergleich möglich, Raum zu warm oder zu kalt |

```yaml
type: custom:fridge-health-card
device: GERÄTE_ID
title: Kühlschrank # optional
```

**Mini-Karte**

Sie benötigt nur eine Zeile und passt auch in die halbe Breite. Ein Tipp öffnet die große Karte als Pop-up. Der Typ ist `custom:fridge-health-mini-card`, die Einstellungen sind gleich.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/eXrshock/ha-fridge-health/main/docs/images/mini-de-dark.png">
  <img src="https://raw.githubusercontent.com/eXrshock/ha-fridge-health/main/docs/images/mini-de-light.png" alt="Mini-Karte in vier Zuständen" width="360">
</picture>

### Beispiel-Automation

```yaml
triggers:
  - trigger: state
    entity_id: sensor.kuhlschrank_zustand
    to: warning
actions:
  - action: persistent_notification.create
    data:
      message: "Kühlschrank: {{ state_translated('sensor.kuhlschrank_mogliche_ursache') }}"
```

### Gut zu wissen

- Die Werte werden bei jeder Sensoränderung und einmal pro Minute aktualisiert. Die Bewertung läuft einmal täglich nach Mitternacht.
- Alle Daten liegen in Home Assistant und hängen nicht vom Recorder ab. Bei Updates bleibt alles Gelernte erhalten.
- Bleibt der Zustand auf *Lernt noch*, waren vermutlich Steckdose, Zähler oder Raumsensor mehr als 10 % des Tages nicht verfügbar. Die Diagnosedatei zeigt jeden Tag und ob er gültig war.
- Ein Tag mit einem unmöglichen Zählersprung (mehr als 5 kWh auf einmal) zählt nicht.
- Wird ein ausgewählter Sensor gelöscht, zeigt Home Assistant einen Reparaturhinweis.
- Der Einfluss der Raumtemperatur beginnt bei 9 % je °C. Nach 20 Tagen lernt das Gerät für jede Reglerstellung seinen eigenen Wert, höchstens 4 Punkte höher oder niedriger. Der verwendete Wert steht im Attribut `room_influence` beim Zustand.

### Bekannte Grenzen

- Geräte mit Inverter-Kompressor oder automatischem Abtauen (No Frost) passen nicht gut. Die Heizung zählt als Laufzeit des Kompressors.
- Für Meldungen müssen Home Assistant, Netzwerk und Handy funktionieren. Bei einem Stromausfall kommt keine Meldung.
- Ein Temperatursensor, der sich 12 Stunden nicht gemeldet hat, zum Beispiel mit leerer Batterie, gilt als nicht erreichbar.
- Die Diagnosedatei enthält die täglichen Türöffnungen und die Namen deiner Entitäten. Sieh sie dir an, bevor du sie weitergibst. Die Namen deiner Handys werden entfernt.

### Entfernen

Den Eintrag *Fridge Health* unter *Geräte & Dienste* löschen. Dabei werden auch die gesammelten Daten gelöscht. Danach die Integration in HACS entfernen und Home Assistant neu starten.

### Haftungsausschluss

Nutzung auf eigene Gefahr. Die Software wird ohne Gewährleistung bereitgestellt. Für Schäden wie verdorbene Lebensmittel, defekte Geräte oder Stromkosten wird nicht gehaftet, soweit das gesetzlich zulässig ist. Die Meldungen sind nur Hinweise und können falsch sein oder ausbleiben.

**Diese Integration ist keine Sicherheitseinrichtung.** Ihre Meldungen ersetzen weder einen eigenen Temperaturalarm für Lebensmittel oder Medikamente noch die Prüfung durch eine Fachkraft. Dies ist ein privates Projekt ohne Verbindung zu Geräteherstellern, Home Assistant oder Anthropic.

### Lizenz

[MIT](LICENSE)
