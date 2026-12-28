<img src="custom_components/fridge_health/brand/icon.png" alt="Fridge Health" width="96">

# Fridge Health

**[English](#english) | [Deutsch](#deutsch)**

> [!IMPORTANT]
> **This project is entirely AI-generated.** All code, tests, translations, the icon and this documentation were written by an AI (Claude by Anthropic).
>
> **Dieses Projekt ist vollständig KI-generiert.** Der gesamte Code, die Tests, die Übersetzungen, das Icon und diese Dokumentation stammen von einer KI (Claude von Anthropic).

---

## English

A Home Assistant integration that detects **slow degradation** of fridges and freezers, for example a leaking door seal, ice build-up or a dirty condenser.

It only calculates with sensors you already have. It never switches anything, works locally and needs no cloud.

### How it works

1. **Collect:** During the day it adds up consumption, compressor runtime, starts, door openings and room temperature. While the compressor is off, it measures how fast the inside warms up.
2. **Learn:** Learning starts by itself. After 7 valid days there is a preliminary reference, after 14 the final one.
3. **Compare:** After about 12 days there is a preliminary assessment, after 3 weeks the full one. Every night the last 7 valid days are compared with the reference and corrected for the room temperature.

By itself, the reference **only ever gets better, never worse**. Otherwise slow wear would be learned as normal.

### What it detects by itself

| Consumption and runtime | Inside | Meaning |
|---|---|---|
| rise | colder | Thermostat turned up. This setting gets its own reference. |
| rise | same | Wear: notice or warning |
| rise | warmer | Cools poorly: warning |
| fall | warmer | Thermostat turned down. This setting gets its own reference. |
| fall | same | Improved, for example defrosted. After 14 stable days this becomes the new reference. |

- A changed thermostat is confirmed after 3 days. Small steps can go unnoticed.
- Single days, for example with fast cooling, and days with missing data are skipped.
- Defrosting is detected when the freezer stays above 0 °C for an hour. That day and the next are skipped.
- Loading food causes no false alarm: single days do not count in the comparison, and days on which the door was open for a very long time are not used as a reference.
- A better reference is only used if fewer door openings, a warmer inside or a different room temperature do not explain the lower consumption.

| Condition | Meaning |
|---|---|
| Collecting data | About 12 days, or 5 days after defrosting with a final reference |
| Good | Consumption is close to the reference |
| Better than reference | 10 % or more below the reference |
| Notice | 15 % or more above the reference. While the assessment is preliminary, no message is sent. |
| Warning | 30 % or more above the reference |
| Room too warm or too cold | Room differs by more than 3 °C from the reference, no assessment |

### Immediate messages

| Message | Default |
|---|---|
| Door is open | after 5 minutes |
| Fridge too warm | above 10 °C for 60 minutes |
| Freezer too warm | above -10 °C for 60 minutes |
| Sensor not reachable | for 60 minutes |

Choose the phones, the messages and the limits in the options. Every message can be turned off. It disappears when the door is closed or the temperature is fine again. If the sensor fails in the meantime, the message stays until there is a good value. Each of them is also available as a binary sensor.

### Possible causes

| Possible cause | Derived from |
|---|---|
| Door is opened more often or longer | 30 % more openings, or open 50 % longer |
| Fridge or freezer door seal | That compartment warms up 25 % faster while the compressor is off |
| Ice or dirty condenser | Higher consumption without one of the signs above |
| Cools poorly | Longer runtime, but warmer inside |

The possible cause is a hint, not a diagnosis.

### Requirements

- Home Assistant 2026.9 or newer
- A plug that measures power (W) and energy (kWh, a meter that only counts up)
- A temperature sensor in the room
- Recommended: temperature sensors in the fridge and freezer and a door contact. One contact for both doors is enough. Without them, a changed thermostat, defrosting, a better reference and the cause cannot be detected.

The compressor must switch on and off. Appliances with an inverter compressor that runs almost all the time are not a good fit.

### Installation with HACS

1. Add `https://github.com/eXrshock/ha-fridge-health` as a custom repository of the type *Integration*.
2. Download *Fridge Health* and restart Home Assistant.
3. Add the integration *Fridge Health* and choose your sensors.

### Getting started

1. Defrost the freezer, clean the condenser and check the door seals. The reference should show the appliance in good condition.
2. Set up the integration. It learns by itself.
3. Choose the phones for notifications in the options.

The button *New reference* discards everything learned and is only needed in special cases, for example for a new appliance or a new location. Limits and the power threshold of the compressor can be changed in the options.

### Example automation

```yaml
triggers:
  - trigger: state
    entity_id: sensor.fridge_condition
    to: warning
actions:
  - action: persistent_notification.create
    data:
      message: "Fridge: {{ states('sensor.fridge_possible_cause') }}"
```

### Good to know

- Values are updated when a sensor changes and once a minute. The assessment runs once a day after midnight.
- All data is stored in Home Assistant and does not depend on the recorder.
- If the condition stays on *Collecting data*, a sensor was probably unavailable for more than 10 % of the day. The diagnostics file lists every day and whether it was valid.
- If a chosen sensor is deleted, Home Assistant shows a repair notice.
- The room correction (9 % per °C) is an estimate and can be changed in the options.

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

Sie rechnet nur mit Sensoren, die du schon hast. Sie schaltet nichts, arbeitet lokal und braucht keine Cloud.

### So funktioniert es

1. **Sammeln:** Tagsüber werden Verbrauch, Laufzeit des Kompressors, Starts, Türöffnungen und Raumtemperatur erfasst. Steht der Kompressor, wird gemessen, wie schnell es innen warm wird.
2. **Lernen:** Das Lernen startet von selbst. Nach 7 gültigen Tagen gibt es eine vorläufige Referenz, nach 14 die endgültige.
3. **Vergleichen:** Nach etwa 12 Tagen gibt es eine vorläufige Bewertung, nach 3 Wochen die volle. Jede Nacht werden die letzten 7 gültigen Tage mit der Referenz verglichen. Die Raumtemperatur wird dabei herausgerechnet.

Von selbst wird die Referenz **nur besser, nie schlechter**. Sonst würde schleichender Verschleiß als normal gelernt.

### Was sie selbst erkennt

| Verbrauch und Laufzeit | Innen | Bedeutung |
|---|---|---|
| steigen | kälter | Regler höher gestellt. Diese Einstellung bekommt eine eigene Referenz. |
| steigen | gleich | Verschleiß: Hinweis oder Warnung |
| steigen | wärmer | Kühlt schlecht: Warnung |
| sinken | wärmer | Regler niedriger gestellt. Diese Einstellung bekommt eine eigene Referenz. |
| sinken | gleich | Besser geworden, zum Beispiel abgetaut. Nach 14 stabilen Tagen wird das die neue Referenz. |

- Ein verstellter Regler gilt nach 3 Tagen als sicher. Kleine Schritte können unbemerkt bleiben.
- Einzelne Tage, zum Beispiel mit Schnellkühlen, und Tage mit fehlenden Daten zählen nicht.
- Abtauen wird erkannt, wenn das Eisfach eine Stunde lang über 0 °C bleibt. Dieser und der nächste Tag zählen nicht.
- Einräumen löst keinen Fehlalarm aus: Einzelne Tage zählen im Vergleich nicht, und Tage mit sehr lange geöffneter Tür kommen nicht in die Referenz.
- Eine bessere Referenz gilt nur, wenn weniger Türöffnungen, höhere Innentemperaturen oder eine andere Raumtemperatur den geringeren Verbrauch nicht erklären.

| Zustand | Bedeutung |
|---|---|
| Sammelt Daten | Etwa 12 Tage, nach dem Abtauen mit endgültiger Referenz 5 Tage |
| Gut | Verbrauch liegt nahe an der Referenz |
| Besser als Referenz | Mindestens 10 % unter der Referenz |
| Hinweis | Mindestens 15 % über der Referenz. Solange die Bewertung vorläufig ist, kommt keine Meldung. |
| Warnung | Mindestens 30 % über der Referenz |
| Raum zu warm oder zu kalt | Raum weicht um mehr als 3 °C von der Referenz ab, keine Bewertung |

### Sofort-Meldungen

| Meldung | Voreinstellung |
|---|---|
| Tür steht offen | nach 5 Minuten |
| Kühlfach zu warm | über 10 °C für 60 Minuten |
| Eisfach zu warm | über -10 °C für 60 Minuten |
| Sensor nicht erreichbar | für 60 Minuten |

Handys, Meldungen und Grenzwerte werden in den Optionen ausgewählt. Jede Meldung lässt sich abschalten. Sie verschwindet, wenn die Tür zu ist oder die Temperatur wieder stimmt. Fällt der Sensor zwischendurch aus, bleibt sie, bis wieder ein guter Wert da ist. Jede davon gibt es auch als Binärsensor.

### Mögliche Ursachen

| Verdacht | Abgeleitet aus |
|---|---|
| Tür wird öfter oder länger geöffnet | 30 % mehr Öffnungen oder 50 % länger offen |
| Dichtung Kühlfach oder Eisfach | Das Fach wird in den Laufpausen 25 % schneller warm |
| Eis oder Kühlkörper verschmutzt | Mehrverbrauch ohne eines der Anzeichen darüber |
| Kühlt schlecht | Längere Laufzeit, aber innen wärmer |

Der Verdacht ist ein Hinweis, keine Diagnose.

### Voraussetzungen

- Home Assistant 2026.9 oder neuer
- Eine Steckdose, die Leistung (W) und Energie (kWh, fortlaufender Zähler) misst
- Ein Temperatursensor im Raum
- Empfohlen: Temperatursensoren in Kühlfach und Eisfach und ein Türkontakt. Ein Kontakt für beide Türen reicht. Ohne sie lassen sich ein verstellter Regler, das Abtauen, eine bessere Referenz und die Ursache nicht erkennen.

Der Kompressor muss sich ein- und ausschalten. Für Geräte mit Inverter-Kompressor, der fast ständig läuft, ist die Integration nicht gut geeignet.

### Installation mit HACS

1. `https://github.com/eXrshock/ha-fridge-health` als benutzerdefiniertes Repository vom Typ *Integration* hinzufügen.
2. *Fridge Health* herunterladen und Home Assistant neu starten.
3. Die Integration *Fridge Health* hinzufügen und die Sensoren auswählen.

### Erste Schritte

1. Eisfach abtauen, Kühlkörper reinigen und Türdichtungen prüfen. Die Referenz soll das Gerät in gutem Zustand zeigen.
2. Integration einrichten. Sie lernt von selbst.
3. In den Optionen die Handys für Benachrichtigungen auswählen.

Der Knopf *Neue Referenz* verwirft alles Gelernte und ist nur in Sonderfällen nötig, zum Beispiel bei einem neuen Gerät oder Standort. Grenzwerte und die Leistungsschwelle des Kompressors lassen sich in den Optionen ändern.

### Beispiel-Automation

```yaml
triggers:
  - trigger: state
    entity_id: sensor.kuhlschrank_zustand
    to: warning
actions:
  - action: persistent_notification.create
    data:
      message: "Kühlschrank: {{ states('sensor.kuhlschrank_verdacht') }}"
```

### Gut zu wissen

- Die Werte werden bei jeder Sensoränderung und einmal pro Minute aktualisiert. Die Bewertung läuft einmal täglich nach Mitternacht.
- Alle Daten liegen in Home Assistant und hängen nicht vom Recorder ab.
- Bleibt der Zustand auf *Sammelt Daten*, war vermutlich ein Sensor mehr als 10 % des Tages nicht verfügbar. Die Diagnosedatei zeigt jeden Tag und ob er gültig war.
- Wird ein ausgewählter Sensor gelöscht, zeigt Home Assistant einen Reparaturhinweis.
- Die Raumkorrektur (9 % je °C) ist ein Schätzwert und lässt sich in den Optionen ändern.

### Entfernen

Den Eintrag *Fridge Health* unter *Geräte & Dienste* löschen. Dabei werden auch die gesammelten Daten gelöscht. Danach die Integration in HACS entfernen und Home Assistant neu starten.

### Haftungsausschluss

Nutzung auf eigene Gefahr. Die Software wird ohne Gewährleistung bereitgestellt. Für Schäden wie verdorbene Lebensmittel, defekte Geräte oder Stromkosten wird nicht gehaftet, soweit das gesetzlich zulässig ist. Die Meldungen sind nur Hinweise und können falsch sein oder ausbleiben.

**Diese Integration ist keine Sicherheitseinrichtung.** Ihre Meldungen ersetzen weder einen eigenen Temperaturalarm für Lebensmittel oder Medikamente noch die Prüfung durch eine Fachkraft. Dies ist ein privates Projekt ohne Verbindung zu Geräteherstellern, Home Assistant oder Anthropic.

### Lizenz

[MIT](LICENSE)
