"""Tests of the calculation. Run with: python -m unittest discover -s tests"""

from datetime import datetime, timedelta
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from zoneinfo import ZoneInfo

PATH = Path(__file__).parents[1] / "custom_components/fridge_health/logic.py"
SPEC = importlib.util.spec_from_file_location("logic", PATH)
logic = importlib.util.module_from_spec(SPEC)
sys.modules["logic"] = logic
SPEC.loader.exec_module(logic)

TZ = ZoneInfo("America/New_York")


class Simulation:
    """Feeds a calculator with a simple fridge, one step per minute."""

    def __init__(self, start=datetime(2026, 1, 5, tzinfo=TZ)):
        self.calc = logic.Calculator()
        self.time = start.timestamp()
        self.meter = 100.0
        self.minute = 0

    @property
    def now(self):
        return datetime.fromtimestamp(self.time, TZ)

    def run(
        self,
        days,
        *,
        on=60,
        off=120,
        watts=75,
        room=21.0,
        openings=0,
        fridge_rate=0.4,
        freezer_rate=1.6,
        offline=False,
        cold=0,
        freezer=-21,
    ):
        calc = self.calc
        end = (self.now + timedelta(days=days)).timestamp()
        while self.time < end:
            now = self.now
            calc.advance(now)
            if not offline:
                phase = self.minute % (on + off)
                running = phase < on
                # Falls evenly during a run and rises evenly during a pause
                part_of_pause = (
                    (1 - phase / on if running else (phase - on) / off) * off / 60
                )
                calc.room = room
                temps = {
                    "fridge": 5 - cold + fridge_rate * part_of_pause,
                    "freezer": freezer - cold + freezer_rate * part_of_pause,
                }
                for part, value in temps.items():
                    calc.set_temperature(part, value)
                calc.set_compressor(running, now)
                if running:
                    self.meter += watts / 1000 / 60
                calc.set_energy(self.meter, now)
                if openings and running and self.minute % (1440 // openings) < 2:
                    calc.set_door("fridge", self.minute % 2 == 0, now)
                self.minute += 1
            self.time += 60
        return calc.assess()


class LogicTest(unittest.TestCase):
    def reference(self, **kwargs):
        sim = Simulation()
        sim.calc.advance(sim.now)
        sim.calc.set_door("fridge", False, sim.now)
        result = sim.run(23, **kwargs)
        self.assertEqual(result.condition, logic.GOOD)
        return sim

    def types(self, sim):
        return [event["type"] for event in sim.calc.events]

    def test_learning_starts_by_itself(self):
        result = Simulation().run(8.5)
        self.assertEqual((result.condition, result.days), (logic.LEARNING, 7))

    def test_values_of_a_day(self):
        sim = Simulation()
        sim.run(2.1)
        day = sim.calc.records[1]
        self.assertTrue(day["valid"])
        self.assertAlmostEqual(day["kwh"], 0.6, places=2)
        self.assertAlmostEqual(day["duty"], 33.3, delta=0.2)
        self.assertAlmostEqual(day["watts"], 75, delta=1)
        self.assertEqual(day["starts"], 8)
        self.assertAlmostEqual(day["freezer_rate"], 1.6, delta=0.05)
        self.assertAlmostEqual(day["fridge_rate"], 0.4, delta=0.05)

    def test_good_stays_good(self):
        sim = self.reference()
        self.assertAlmostEqual(sim.run(30).extra_consumption, 0, delta=1)

    def test_ice(self):
        result = self.reference().run(9, on=80, off=120)
        self.assertEqual(
            (result.condition, result.cause), (logic.NOTICE, logic.CAUSE_ICE)
        )

    def test_fridge_seal(self):
        result = self.reference().run(9, on=90, off=90, fridge_rate=0.6)
        self.assertEqual(
            (result.condition, result.cause), (logic.WARNING, logic.CAUSE_FRIDGE_SEAL)
        )

    def test_freezer_seal(self):
        result = self.reference().run(9, on=90, off=100, freezer_rate=2.4)
        self.assertEqual(result.cause, logic.CAUSE_FREEZER_SEAL)

    def test_speeds_of_a_day(self):
        sim = Simulation()
        sim.run(2.1)
        day = sim.calc.records[1]
        self.assertAlmostEqual(day["fridge_cool"], 0.8, delta=0.03)
        self.assertAlmostEqual(day["freezer_cool"], 3.2, delta=0.05)

    def test_less_food_is_no_fault(self):
        # Everything changes faster, but the consumption stays the same
        sim = self.reference()
        result = sim.run(9, on=48, off=96, freezer_rate=2, fridge_rate=0.5)
        self.assertEqual((result.condition, result.cause), (logic.GOOD, "none"))
        self.assertAlmostEqual(result.change["freezer_rate"], 25, delta=3)

    def test_less_food_is_not_mistaken_for_a_seal(self):
        result = self.reference().run(
            9, on=48, off=76, freezer_rate=2.4, fridge_rate=0.6
        )
        self.assertEqual(result.condition, logic.NOTICE)
        self.assertEqual(result.cause, logic.CAUSE_UNCLEAR)

    def test_warm_room_is_not_mistaken_for_a_seal(self):
        # At 24 °C, 19 % more heat enters a fridge of 5 °C than at 21 °C
        result = self.reference().run(
            9, on=80, off=110, room=23.9, fridge_rate=0.5, watts=95
        )
        self.assertIn(result.condition, (logic.NOTICE, logic.WARNING))
        self.assertNotEqual(result.cause, logic.CAUSE_FRIDGE_SEAL)

    def test_less_refrigerant(self):
        result = self.reference().run(9, on=95, off=120, watts=69)
        self.assertEqual(result.cause, logic.CAUSE_LESS_REFRIGERANT)

    def test_reference_without_cooling_speed(self):
        sim = self.reference()
        for entry in sim.calc.references.values():
            del entry["values"]["fridge_cool"], entry["values"]["freezer_cool"]
        result = sim.run(9, on=90, off=90, fridge_rate=0.6)
        self.assertEqual(result.cause, logic.CAUSE_FRIDGE_SEAL)

    def test_door_disturbs_the_speed(self):
        for opened, minutes, counts in (
            (55, 0, True),
            (45, 10, False),
            (90, 0, False),
            (150, 0, False),
        ):
            sim = Simulation()
            sim.run(1)
            sim.calc.set_door("shared", False, sim.now)
            sim.run(opened / 1440)
            values = len(sim.calc.day.fridge_rates)
            sim.calc.set_door("shared", True, sim.now)
            sim.run(minutes / 1440)
            sim.calc.set_door("shared", False, sim.now)
            sim.run((185 - opened - minutes) / 1440)
            self.assertEqual(len(sim.calc.day.fridge_rates) > values, counts, opened)

    def test_long_openings_take_longer(self):
        calc = logic.Calculator()
        now = Simulation().now
        calc.set_door("shared", False, now)

        def open_door(minutes):
            nonlocal now
            calc.set_door("shared", True, now)
            now += timedelta(minutes=minutes)
            calc.set_door("shared", False, now)
            return (calc._door_calm["shared"] - now).total_seconds() / 60

        self.assertAlmostEqual(open_door(0.5), 37.5)
        now += timedelta(hours=1)
        self.assertAlmostEqual(open_door(4), 90)
        # The heat of several openings adds up
        now += timedelta(minutes=10)
        self.assertAlmostEqual(open_door(1), 94)
        self.assertAlmostEqual(open_door(60), 240)

    def test_room_influence_is_learned(self):
        calc = logic.Calculator(correction=9)
        calc.start = "2025-12-31"
        for number in range(60):
            room = 21 + (number * 7 % 11 - 5) * 0.4
            calc.add_record(
                self.record(
                    number, room=room, kwh=0.6 * (1 + 0.05 * (room - 21)), duty=33
                )
            )
        self.assertAlmostEqual(calc.room_correction, 5, delta=0.3)

        # A steady room says nothing, so the configured value stays
        calc = logic.Calculator(correction=9)
        calc.start = "2025-12-31"
        for number in range(60):
            kwh = 0.6 + 0.02 * (number % 3 - 1)
            calc.add_record(
                self.record(number, room=21 + 0.02 * (number % 2), kwh=kwh, duty=33)
            )
        self.assertAlmostEqual(calc.room_correction, 9, delta=0.5)

    def test_fault_in_warm_weather_is_not_learned(self):
        calc = logic.Calculator(correction=9)
        calc.start = "2025-12-31"
        for number in range(60):
            fault = number >= 30
            room = 21 + (number % 5 - 2) * 0.3 + 2 * fault
            kwh = 0.6 * (1 + 0.09 * (room - 21)) * (1.3 if fault else 1)
            calc.add_record(self.record(number, room=room, kwh=kwh, duty=33))
        self.assertIn(calc.assess().condition, (logic.NOTICE, logic.WARNING))
        self.assertLessEqual(calc.room_correction, 13)

        # The learned value survives a restart
        restored = logic.Calculator(correction=9)
        restored.load(json.loads(json.dumps(calc.dump())))
        self.assertEqual(restored.room_correction, calc.room_correction)

    def test_trend(self):
        calc = logic.Calculator()
        calc.start = "2025-12-31"
        for number in range(110):
            calc.add_record(self.record(number, room=21, kwh=0.6, duty=33))
        self.assertIsNone(calc.trend())
        for number in range(110, 420):
            calc.add_record(
                self.record(
                    number, room=21, kwh=0.6 * (1 + number / 365 * 0.06), duty=33
                )
            )
        trend = calc.trend()
        self.assertAlmostEqual(trend["change"], 6.6, delta=0.3)
        self.assertTrue(trend["since"].startswith("2026-0"))

    def test_door(self):
        sim = self.reference(openings=20)
        result = sim.run(9, on=80, off=120, openings=48)
        self.assertEqual(result.cause, logic.CAUSE_DOOR)

    def test_shared_door(self):
        sim = Simulation()
        sim.run(1)
        sim.calc.set_door("shared", False, sim.now)
        sim.run(120 / 1440)
        sim.calc.set_door("shared", True, sim.now)
        sim.calc.set_door("shared", False, sim.now)
        sim.run(250 / 1440)
        day = sim.calc.day
        self.assertEqual(day.shared_openings, 1)
        # The pause with an open door is not measured for either compartment
        self.assertEqual((len(day.fridge_rates), len(day.freezer_rates)), (1, 1))
        self.assertEqual(day.close(86400)["openings"], 1)

    def test_more_power(self):
        result = self.reference().run(9, watts=90)
        self.assertEqual(result.cause, logic.CAUSE_ICE)

    def record(self, number, **values):
        day = datetime(2026, 1, 1, tzinfo=TZ) + timedelta(days=number)
        return {
            "date": day.date().isoformat(),
            "valid": True,
            "point": None,
            "defrosted": False,
            "kwh": 0.65,
            "room": 21,
            "duty": 33,
            "watts": 75,
            "openings": 20,
            "open_minutes": 10,
            "freezer_rate": 1.6,
            "fridge_rate": 0.4,
            "fridge_mean": 7,
            "fridge_min": 6.5,
            "freezer_mean": -19,
            "freezer_min": -20,
            **values,
        }

    def records(self, *groups):
        calc = logic.Calculator()
        calc.start = "2025-12-31"
        number = 0
        for count, values in groups:
            for _ in range(count):
                calc.add_record(self.record(number, **values))
                number += 1
        return calc

    def test_preliminary_assessment(self):
        calc = self.records((11, {}))
        self.assertEqual(calc.assess().condition, logic.LEARNING)
        calc = self.records((12, {}))
        result = calc.assess()
        self.assertEqual((result.condition, result.preliminary), (logic.GOOD, True))
        self.assertEqual(result.days, 12)
        # The assessment goes on without a break while the reference gets better
        for number in range(12, 21):
            self.assertTrue(calc.assess().preliminary)
            calc.add_record(self.record(number))
            self.assertEqual(calc.assess().condition, logic.GOOD)
        result = calc.assess()
        self.assertEqual((result.preliminary, result.progress), (False, 100))

    def test_early_fault_is_not_learned(self):
        calc = self.records((7, {}), (20, {"kwh": 0.95}))
        self.assertEqual(calc.assess().condition, logic.WARNING)
        self.assertAlmostEqual(calc.assess().reference["kwh"], 0.65)

    def test_defrost_discards_preliminary_reference(self):
        calc = self.records((9, {"kwh": 0.8}))
        self.assertTrue(calc.references)
        calc.add_record(self.record(9, defrosted=True, valid=False))
        self.assertFalse(calc.references)

    def test_moved_room_sensor(self):
        calc = self.records((21, {}), (3, {"room": 7}), (4, {}))
        self.assertEqual(calc.assess().condition, logic.GOOD)
        self.assertEqual(calc.assess().current["room"], 21)

    def test_shopping_day(self):
        shopping = {"kwh": 1.1, "open_minutes": 45}
        calc = self.records((5, {}), (1, shopping), (9, {}))
        reference = calc.assess().reference
        self.assertAlmostEqual(reference["kwh"], 0.65)
        calc = self.records((14, {}), (3, {}), (1, shopping), (3, {}))
        self.assertEqual(calc.assess().condition, logic.GOOD)

    def test_door_open_longer(self):
        calc = self.records((14, {}), (7, {"kwh": 0.8, "open_minutes": 25}))
        self.assertEqual(calc.assess().cause, logic.CAUSE_DOOR)

    def test_data_of_older_version(self):
        calc = self.records((14, {}))
        for record in calc.records:
            del record["open_minutes"]
        del calc.references["1"]["values"]["open_minutes"]
        for number in range(14, 21):
            calc.add_record(self.record(number, kwh=0.8, duty=41))
        self.assertEqual(calc.assess().cause, logic.CAUSE_ICE)

    def test_short_warm_moment_is_no_defrost(self):
        sim = Simulation()
        sim.run(1.5)
        sim.run(0.03, freezer=3)
        sim.run(1)
        self.assertFalse(any(day["defrosted"] for day in sim.calc.records))

    def test_slow_degradation_is_not_learned(self):
        sim = self.reference()
        for step in range(1, 13):
            result = sim.run(14, on=60 + 2 * step)
        self.assertIn(result.condition, (logic.NOTICE, logic.WARNING))

    def test_warm_room_is_corrected(self):
        sim = self.reference()
        result = sim.run(9, on=74, off=120, room=23)
        self.assertEqual(result.condition, logic.GOOD)
        self.assertEqual(
            sim.run(9, on=90, off=100, room=26).condition, logic.ROOM_OUT_OF_RANGE
        )

    def test_fast_cooling_is_ignored(self):
        sim = self.reference()
        sim.run(1, on=300, off=120, cold=5)
        result = sim.run(3)
        self.assertEqual(result.condition, logic.GOOD)
        self.assertEqual(self.types(sim), [])

    def test_changed_setting(self):
        sim = self.reference()
        result = sim.run(5, on=90, off=110, cold=4)
        self.assertEqual(result.condition, logic.LEARNING)
        self.assertEqual(self.types(sim), [logic.EVENT_COLDER])
        self.assertAlmostEqual(sim.calc.events[0]["change"], -4, delta=0.3)
        self.assertEqual(sim.run(20, on=90, off=110, cold=4).condition, logic.GOOD)
        # Back to the old setting: the old reference is used again
        sim.run(5)
        self.assertEqual(sim.calc.point, "1")
        self.assertEqual(self.types(sim), [logic.EVENT_COLDER, logic.EVENT_WARMER])
        self.assertEqual(sim.run(8).condition, logic.GOOD)

    def test_turned_down(self):
        sim = self.reference()
        sim.run(5, on=45, off=150, cold=-3)
        self.assertEqual(self.types(sim), [logic.EVENT_WARMER])

    def test_poor_cooling(self):
        sim = self.reference()
        result = sim.run(5, on=100, off=90, cold=-3)
        self.assertEqual(
            (result.condition, result.cause), (logic.WARNING, logic.CAUSE_POOR_COOLING)
        )
        self.assertEqual(self.types(sim), [logic.EVENT_POOR_COOLING])
        self.assertNotEqual(sim.run(3).cause, logic.CAUSE_POOR_COOLING)

    def test_defrost_while_learning(self):
        sim = Simulation()
        sim.run(10, on=80)
        sim.run(0.3, on=0, off=1440, freezer=5)
        result = sim.run(10, openings=20)
        self.assertEqual(result.condition, logic.LEARNING)
        self.assertLess(result.days, 10)
        self.assertEqual(self.types(sim), [logic.EVENT_DEFROSTED])
        self.assertEqual(sim.run(14, openings=20).condition, logic.GOOD)
        self.assertAlmostEqual(sim.calc.assess().reference["kwh"], 0.6, delta=0.02)

    def test_reference_improves(self):
        sim = self.reference(on=80, openings=20)
        self.assertEqual(sim.run(9, openings=20).condition, logic.BETTER_THAN_REFERENCE)
        sim.run(8, openings=20)
        self.assertEqual(self.types(sim), [logic.EVENT_IMPROVED])
        self.assertEqual(sim.run(8, openings=20).condition, logic.GOOD)
        # Ice builds up again and is noticed early
        self.assertEqual(sim.run(9, on=90, openings=20).condition, logic.NOTICE)

    def test_holiday_does_not_improve_reference(self):
        sim = self.reference(on=80, openings=20)
        sim.run(25, openings=4)
        self.assertEqual(self.types(sim), [])

    def test_new_reference(self):
        sim = self.reference()
        sim.calc.new_reference(sim.now)
        self.assertEqual(sim.calc.assess().days, 0)
        self.assertEqual(sim.run(23, on=80).condition, logic.GOOD)

    def test_outage(self):
        sim = self.reference()
        sim.calc.set_compressor(None, sim.now)
        sim.calc.set_energy(None, sim.now)
        sim.run(3, offline=True)
        sim.meter += 3  # counted by the plug meanwhile
        result = sim.run(9)
        self.assertEqual(result.condition, logic.GOOD)
        self.assertLess(max(day["kwh"] for day in sim.calc.records), 0.7)

    def test_energy_during_outage(self):
        sim = Simulation()
        sim.run(1.3)
        sim.calc.set_compressor(None, sim.now)
        sim.calc.set_energy(None, sim.now)
        sim.run(2 / 24, offline=True)
        sim.meter += 0.05
        sim.run(1)
        day = sim.calc.records[1]
        self.assertTrue(day["valid"])
        self.assertAlmostEqual(day["kwh"], 0.65, delta=0.01)

    def test_energy_during_outage_over_midnight(self):
        sim = Simulation()
        sim.run(1.96)
        sim.calc.set_compressor(None, sim.now)
        sim.calc.set_energy(None, sim.now)
        sim.run(0.08, offline=True)
        sim.meter += 0.05
        sim.run(1)
        for day in sim.calc.records[1:3]:
            self.assertTrue(day["valid"])
            self.assertAlmostEqual(day["kwh"], 0.6, delta=0.03)

    def test_only_meter_fails(self):
        sim = Simulation()
        sim.run(1.3)
        sim.calc.set_energy(None, sim.now)
        set_energy = sim.calc.set_energy
        sim.calc.set_energy = lambda *_: None
        sim.run(1)
        sim.calc.set_energy = set_energy
        sim.run(2)
        self.assertEqual(
            [day["valid"] for day in sim.calc.records], [True, False, False, True]
        )

    def test_impossible_meter_step(self):
        sim = Simulation()
        sim.run(1.5)
        sim.meter += 6
        sim.run(1)
        self.assertEqual([day["valid"] for day in sim.calc.records], [True, False])

    def test_high_correction_in_cold_room(self):
        sim = Simulation()
        sim.calc = logic.Calculator(correction=20)
        sim.run(16, room=24)
        self.assertEqual(sim.run(9, room=19).condition, logic.ROOM_OUT_OF_RANGE)

    def test_door_state(self):
        calc = logic.Calculator()
        now = Simulation().now
        calc.advance(now)
        self.assertFalse(calc.door_state)
        for part in ("fridge", "freezer"):
            calc.set_door(part, False, now)
        calc.set_door("fridge", True, now)
        # It was closed before, so it does not keep the alert
        calc.set_door("freezer", None, now)
        self.assertTrue(calc.door_state)
        calc.set_door("fridge", None, now)
        self.assertIsNone(calc.door_state)
        calc.set_door("fridge", False, now)
        self.assertFalse(calc.door_state)

    def test_restart(self):
        sim = self.reference()
        sim.run(0.5)
        before = sim.calc.day.kwh
        data = json.loads(json.dumps(sim.calc.dump()))
        sim.calc = logic.Calculator()
        sim.calc.load(data)
        sim.time += 300
        sim.meter += 0.005
        sim.run(0.01)
        self.assertGreaterEqual(sim.calc.day.kwh, before + 0.005)
        self.assertEqual(sim.calc.assess().condition, logic.GOOD)

    def test_off_for_days(self):
        sim = Simulation()
        sim.run(1.5)
        data = json.loads(json.dumps(sim.calc.dump()))
        sim.calc = logic.Calculator()
        sim.calc.load(data)
        sim.time += 5 * 86400
        sim.run(2)
        dates = [day["date"] for day in sim.calc.records]
        self.assertEqual(len(dates), len(set(dates)))
        self.assertFalse(sim.calc.records[1]["valid"])

    def test_daylight_saving(self):
        for start in (
            datetime(2026, 3, 7, tzinfo=TZ),
            datetime(2026, 10, 31, tzinfo=TZ),
        ):
            sim = Simulation(start)
            sim.run(3.2)
            self.assertTrue(all(day["valid"] for day in sim.calc.records[:3]))


if __name__ == "__main__":
    unittest.main()
