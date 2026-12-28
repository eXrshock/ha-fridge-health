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
2. **Learn:** After you press *New reference*, the first 14 valid days become a **fixed** reference. It is kept on purpose, so that slow wear is not learned as normal.
3. **Compare:** Every night the last 7 valid days are compared with the reference and corrected for the room temperature.

Each thermostat level has its own reference. Days with fast cooling, a changed level or missing data are skipped.

| Condition | Meaning |
|---|---|
| No reference | *New reference* has not been pressed yet |
| Learning | Collecting data, about 3 weeks |
| Good | Consumption is close to the reference |
| Notice | 15 % or more above the reference |
| Warning | 30 % or more above the reference |
| Room too warm or too cold | Room differs by more than 3 °C from the reference, no assessment |

| Possible cause | Derived from |
|---|---|
| Door is opened more often | 30 % more door openings |
| Fridge or freezer door seal | That compartment warms up 25 % faster while the compressor is off |
| Ice or dirty condenser | Higher consumption without one of the signs above |

The possible cause is a hint, not a diagnosis.

### Requirements

- Home Assistant 2026.3 or newer
- A plug that measures power (W) and energy (kWh, a meter that only counts up)
- A temperature sensor in the room
- Optional: temperature sensors and door contacts for fridge and freezer. They are needed to detect seals and door openings.

The compressor must switch on and off. Appliances with an inverter compressor that runs almost all the time are not a good fit.

### Installation with HACS

1. Add `https://github.com/eXrshock/ha-fridge-health` as a custom repository of the type *Integration*.
2. Download *Fridge Health* and restart Home Assistant.
3. Add the integration *Fridge Health* and choose your sensors.

### Getting started

1. Defrost the freezer, clean the condenser and check the door seals. The reference should show the appliance in good condition.
2. Wait until it is cold again and press *New reference*.
3. When you change the thermostat or start fast cooling, also set it in Home Assistant.

Press *New reference* again after a repair. Limits, phone notifications and the power threshold of the compressor can be changed in the options.

### Disclaimer

Use at your own risk. The software is provided without any warranty, and the author is not liable for damage such as spoiled food, defective appliances or energy costs, as far as the law allows. The messages are only hints and can be wrong or missing.

**This integration is not a safety device.** It does not replace a temperature alarm for food or medicine, nor an inspection by a professional. This is a private project without any connection to appliance manufacturers, Home Assistant or Anthropic.

### License

[MIT](LICENSE)

---

## Deutsch

Eine Home-Assistant-Integration, die **schleichenden Verschleiß** an Kühl- und Gefriergeräten erkennt, zum Beispiel eine undichte Türdichtung, Vereisung oder einen verschmutzten Kühlkörper.

Sie rechnet nur mit Sensoren, die du schon hast. Sie schaltet nichts, arbeitet lokal und braucht keine Cloud.

### So funktioniert es

1. **Sammeln:** Tagsüber werden Verbrauch, Laufzeit des Kompressors, Starts, Türöffnungen und Raumtemperatur erfasst. Steht der Kompressor, wird gemessen, wie schnell es innen warm wird.
2. **Lernen:** Nach dem Druck auf *Neue Referenz* werden die ersten 14 gültigen Tage zur **festen** Referenz. Sie bleibt absichtlich unverändert, damit schleichender Verschleiß nicht als normal gelernt wird.
3. **Vergleichen:** Jede Nacht werden die letzten 7 gültigen Tage mit der Referenz verglichen. Die Raumtemperatur wird dabei herausgerechnet.

Jede Reglerstufe hat ihre eigene Referenz. Tage mit Schnellkühlen, geänderter Stufe oder fehlenden Daten zählen nicht.

| Zustand | Bedeutung |
|---|---|
| Keine Referenz | *Neue Referenz* wurde noch nicht gedrückt |
| Lernt | Daten werden gesammelt, etwa 3 Wochen |
| Gut | Verbrauch liegt nahe an der Referenz |
| Hinweis | Mindestens 15 % über der Referenz |
| Warnung | Mindestens 30 % über der Referenz |
| Raum zu warm oder zu kalt | Raum weicht um mehr als 3 °C von der Referenz ab, keine Bewertung |

| Verdacht | Abgeleitet aus |
|---|---|
| Tür wird öfter geöffnet | 30 % mehr Türöffnungen |
| Dichtung Kühlfach oder Eisfach | Das Fach wird in den Laufpausen 25 % schneller warm |
| Eis oder Kühlkörper verschmutzt | Mehrverbrauch ohne eines der Anzeichen darüber |

Der Verdacht ist ein Hinweis, keine Diagnose.

### Voraussetzungen

- Home Assistant 2026.3 oder neuer
- Eine Steckdose, die Leistung (W) und Energie (kWh, fortlaufender Zähler) misst
- Ein Temperatursensor im Raum
- Optional: Temperatursensoren und Türkontakte für Kühlfach und Eisfach. Ohne sie lassen sich Dichtungen und Türöffnungen nicht erkennen.

Der Kompressor muss sich ein- und ausschalten. Für Geräte mit Inverter-Kompressor, der fast ständig läuft, ist die Integration nicht gut geeignet.

### Installation mit HACS

1. `https://github.com/eXrshock/ha-fridge-health` als benutzerdefiniertes Repository vom Typ *Integration* hinzufügen.
2. *Fridge Health* herunterladen und Home Assistant neu starten.
3. Die Integration *Fridge Health* hinzufügen und die Sensoren auswählen.

### Erste Schritte

1. Eisfach abtauen, Kühlkörper reinigen und Türdichtungen prüfen. Die Referenz soll das Gerät in gutem Zustand zeigen.
2. Warten, bis es wieder kalt ist, dann *Neue Referenz* drücken.
3. Wer am Regler dreht oder Schnellkühlen startet, stellt das auch in Home Assistant ein.

Nach einer Reparatur *Neue Referenz* erneut drücken. Grenzwerte, Benachrichtigungen aufs Handy und die Leistungsschwelle des Kompressors lassen sich in den Optionen ändern.

### Haftungsausschluss

Nutzung auf eigene Gefahr. Die Software wird ohne Gewährleistung bereitgestellt. Für Schäden wie verdorbene Lebensmittel, defekte Geräte oder Stromkosten wird nicht gehaftet, soweit das gesetzlich zulässig ist. Die Meldungen sind nur Hinweise und können falsch sein oder ausbleiben.

**Diese Integration ist keine Sicherheitseinrichtung.** Sie ersetzt weder einen Temperaturalarm für Lebensmittel oder Medikamente noch die Prüfung durch eine Fachkraft. Dies ist ein privates Projekt ohne Verbindung zu Geräteherstellern, Home Assistant oder Anthropic.

### Lizenz

[MIT](LICENSE)
