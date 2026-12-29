"""Calculation logic, independent of Home Assistant.

A day is summed up continuously (Day) and stored as a record at midnight.

The coldest temperatures of a day show at which thermostat setting the appliance
runs. This is called an operating point. Each operating point has its own
reference, with which the latest valid days are compared. By itself, a reference
only ever gets better, so that slow wear is never learned as normal.

The cause is derived from how fast a compartment gets warmer while the compressor
is off and colder while it is running. With the heat capacity C of the content, the
heat q that enters and the cooling capacity Q, the speeds are
    warming = q / C        cooling = (Q - q) / C        total = Q / C
More or less food changes both speeds alike, a leaking seal only the warming, and
ice or a dirty condenser only the total.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass, field, fields
from datetime import date, datetime, timedelta
from statistics import median
from typing import Any

REFERENCE_DAYS = 14
COMPARE_DAYS = 7
# A first assessment is possible earlier, but less exact
EARLY_REFERENCE_DAYS = 7
EARLY_COMPARE_DAYS = 5
MAX_ROOM_DIFFERENCE = 3.0
MIN_COVERAGE = 0.9
MAX_GAP = 3600
MAX_KWH_STEP = 5
MIN_FACTOR = 0.2
PAUSE_SETTLE = 30 * 60
PAUSE_MIN_LENGTH = 20 * 60
RUN_SETTLE = 15 * 60
RUN_MIN_LENGTH = 20 * 60
# An opening disturbs the temperature for a while. The longer the door was open, the
# more heat got into the food and the walls, and the longer it takes.
DOOR_SETTLE = 30 * 60
DOOR_SETTLE_PER_OPEN = 15
DOOR_SETTLE_MAX = 240 * 60
SEAL_WARMING = 20
# A seal affects one compartment. If both get warmer faster, it is something else.
SEAL_ONLY_ONE = 0.5
CAPACITY_LOSS = -10
MORE_COOLING = 10
LESS_POWER = -4
MORE_POWER = 5
SAME_FREEZER = 1.0
MAX_RECORDS = 800
MAX_EVENTS = 50
POINT_SHIFT = 2.0
POINT_CONFIRM_DAYS = 3
POOR_COOLING_DUTY = 1.1
BETTER = 10
BETTER_ROOM_DIFFERENCE = 2.0
BETTER_MIN_OPENINGS = -25
BETTER_MAX_WARMER = 1.0
DEFROST_TEMPERATURE = 0.0
DEFROST_SECONDS = 3600
DOOR_MORE_OPENINGS = 30
DOOR_LONGER_OPEN = 50
DOOR_MIN_EXTRA_MINUTES = 5
UNUSUAL_OPEN_MINUTES = 30
UNUSUAL_ROOM_DIFFERENCE = 5
# Until enough days are known, the configured influence of the room counts
CORRECTION_MIN_DAYS = 20
CORRECTION_UNCERTAINTY = 0.02
# A fault that begins together with warm weather must not be learned as normal
CORRECTION_MAX_CHANGE = 0.04
CORRECTION_MAX_DEVIATION = 0.6
# Days in a row are similar, so three of them say only as much as one
CORRECTION_SIMILAR_DAYS = 3
TREND_DAYS = 28
TREND_MIN_DAYS = 14
TREND_MIN_SPAN = 90
TREND_SPAN = 365

LEARNING = "learning"
GOOD = "good"
BETTER_THAN_REFERENCE = "better"
NOTICE = "notice"
WARNING = "warning"
ROOM_OUT_OF_RANGE = "room_out_of_range"
CONDITIONS = [
    LEARNING,
    GOOD,
    BETTER_THAN_REFERENCE,
    NOTICE,
    WARNING,
    ROOM_OUT_OF_RANGE,
]

CAUSE_NONE = "none"
CAUSE_DOOR = "door_opened_more"
CAUSE_FRIDGE_SEAL = "fridge_seal"
CAUSE_FREEZER_SEAL = "freezer_seal"
CAUSE_ICE = "ice_or_condenser"
CAUSE_LESS_REFRIGERANT = "ice_or_refrigerant"
CAUSE_UNCLEAR = "unclear"
CAUSE_POOR_COOLING = "poor_cooling"
CAUSES = [
    CAUSE_NONE,
    CAUSE_DOOR,
    CAUSE_FRIDGE_SEAL,
    CAUSE_FREEZER_SEAL,
    CAUSE_ICE,
    CAUSE_LESS_REFRIGERANT,
    CAUSE_UNCLEAR,
    CAUSE_POOR_COOLING,
]

EVENT_COLDER = "setting_colder"
EVENT_WARMER = "setting_warmer"
EVENT_DEFROSTED = "defrosted"
EVENT_IMPROVED = "reference_improved"
EVENT_POOR_COOLING = "poor_cooling"
EVENT_NEW_REFERENCE = "new_reference"

type Values = dict[str, float | None]

PARTS = ("fridge", "freezer")
# One contact that cannot tell which of the two doors is open
SHARED = "shared"
CHANGES = (
    "kwh",
    "duty",
    "watts",
    "openings",
    "open_minutes",
    "freezer_rate",
    "fridge_rate",
    "freezer_cool",
    "fridge_cool",
)
SPEEDS = ("freezer_rate", "fridge_rate", "freezer_cool", "fridge_cool")
METRICS = (
    *CHANGES,
    "room",
    "fridge_mean",
    "fridge_min",
    "freezer_mean",
    "freezer_min",
)


def mean(values: Sequence[float | None]) -> float | None:
    """Return the mean, ignoring missing values."""
    known = [value for value in values if value is not None]
    return sum(known) / len(known) if known else None


def elapsed(start: datetime, end: datetime) -> float:
    """Return real seconds between two datetimes, also across DST changes."""
    return end.timestamp() - start.timestamp()


def midnight(day: date, like: datetime) -> datetime:
    """Return the local midnight at which a day starts."""
    return datetime.combine(day, datetime.min.time(), like.tzinfo)


def middle(values: Sequence[float | None]) -> float | None:
    """Return the median, ignoring missing values."""
    known = [value for value in values if value is not None]
    return float(median(known)) if known else None


class Slope:
    """Straight line through values, weighted by how long they lasted."""

    def __init__(self) -> None:
        """Initialize the sums."""
        self._w = self._x = self._y = self._xx = self._xy = 0.0

    def add(self, hours: float, value: float, weight: float) -> None:
        """Add a value."""
        self._w += weight
        self._x += weight * hours
        self._y += weight * value
        self._xx += weight * hours * hours
        self._xy += weight * hours * value

    @property
    def value(self) -> float | None:
        """Return the change per hour."""
        spread = self._w * self._xx - self._x * self._x
        if spread <= 0:
            return None
        return (self._w * self._xy - self._x * self._y) / spread


@dataclass
class Phase:
    """A run or a pause of the compressor."""

    since: datetime
    running: bool
    slopes: dict[str, Slope] = field(
        default_factory=lambda: {part: Slope() for part in PARTS}
    )

    @property
    def settle(self) -> int:
        """Return after how many seconds the temperature changes steadily."""
        return RUN_SETTLE if self.running else PAUSE_SETTLE

    @property
    def length(self) -> int:
        """Return for how many seconds it has to be measured at least."""
        return RUN_MIN_LENGTH if self.running else PAUSE_MIN_LENGTH


@dataclass
class Day:
    """Running totals of one day."""

    date: str
    running_s: float = 0
    known_s: float = 0
    kwh: float = 0
    room_sum: float = 0
    room_s: float = 0
    starts: int = 0
    fridge_openings: int = 0
    freezer_openings: int = 0
    shared_openings: int = 0
    open_s: float = 0
    has_door: bool = False
    above_zero_s: float = 0
    defrosted: bool = False
    temp_sum: dict[str, float] = field(default_factory=dict)
    temp_s: dict[str, float] = field(default_factory=dict)
    temp_min: dict[str, float] = field(default_factory=dict)
    freezer_rates: list[float] = field(default_factory=list)
    fridge_rates: list[float] = field(default_factory=list)
    freezer_cools: list[float] = field(default_factory=list)
    fridge_cools: list[float] = field(default_factory=list)
    # Time around midnight for which the energy is not known
    kwh_lost_s: float = 0

    def close(self, length_s: float) -> dict[str, Any]:
        """Turn the totals into a record."""
        # Extrapolate to the whole day. The meter itself goes on counting during an
        # outage, so energy is only missing if the outage lasted over midnight.
        kwh = self.kwh
        if self.kwh_lost_s < length_s / 2:
            kwh *= length_s / (length_s - self.kwh_lost_s)
        duty = self.running_s / self.known_s if self.known_s else 0
        hours = duty * length_s / 3600
        valid = (
            self.known_s >= MIN_COVERAGE * length_s
            and self.room_s >= MIN_COVERAGE * length_s
            and self.running_s > 0
            and self.kwh_lost_s <= (1 - MIN_COVERAGE) * length_s
            and kwh > 0
            and not self.defrosted
        )
        return {
            "date": self.date,
            "valid": valid,
            "point": None,
            "defrosted": self.defrosted,
            "kwh": round(kwh, 4),
            "room": round(self.room_sum / self.room_s, 2) if self.room_s else None,
            "duty": round(self.running_s / self.known_s * 100, 2)
            if self.known_s
            else None,
            "watts": round(kwh * 1000 / hours, 1) if hours else None,
            "starts": self.starts,
            "openings": self.fridge_openings
            + self.freezer_openings
            + self.shared_openings,
            "open_minutes": round(self.open_s / 60, 1) if self.has_door else None,
            # The median ignores phases in which food was put in or taken out
            "freezer_rate": middle(self.freezer_rates),
            "fridge_rate": middle(self.fridge_rates),
            "freezer_cool": middle(self.freezer_cools),
            "fridge_cool": middle(self.fridge_cools),
            **{
                f"{part}_mean": round(self.temp_sum[part] / self.temp_s[part], 2)
                if self.temp_s.get(part)
                else None
                for part in PARTS
            },
            **{f"{part}_min": self.temp_min.get(part) for part in PARTS},
        }


@dataclass
class Assessment:
    """Result of the comparison with the reference."""

    condition: str = LEARNING
    cause: str = CAUSE_NONE
    extra_consumption: float | None = None
    days: int = 0
    preliminary: bool = False
    reference: Values | None = None
    current: Values | None = None
    change: dict[str, int | None] = field(default_factory=dict)

    @property
    def progress(self) -> int:
        """Return the learning progress in percent."""
        return round(self.days / (REFERENCE_DAYS + COMPARE_DAYS) * 100)


def _summary(days: list[dict[str, Any]]) -> Values:
    return {
        metric: (middle if metric in SPEEDS else mean)(
            [day.get(metric) for day in days]
        )
        for metric in METRICS
    }


def _changes(current: Values, ref: Values) -> dict[str, int | None]:
    changes: dict[str, int | None] = {}
    for metric in CHANGES:
        # Older references do not know every value
        old, new = ref.get(metric), current.get(metric)
        changes[metric] = (
            None if not old or old < 0 or new is None else round((new / old - 1) * 100)
        )
    return changes


class Calculator:
    """Collects daily values and assesses them."""

    def __init__(
        self,
        *,
        notice: float = 15,
        warning: float = 30,
        correction: float = 9,
    ) -> None:
        """Initialize the calculator."""
        self.notice = notice
        self.warning = warning
        self.correction = correction / 100
        self.records: list[dict[str, Any]] = []
        self.references: dict[str, dict[str, Any]] = {}
        self.start: str | None = None
        self.point = "1"
        self.last_defrost: str | None = None
        self.poor_cooling = False
        self.events: list[dict[str, Any]] = []
        self.new_events: list[dict[str, Any]] = []
        self._pending: list[dict[str, Any]] = []
        self.day: Day | None = None

        self.compressor: bool | None = None
        self.room: float | None = None
        self.temps: Values = {"fridge": None, "freezer": None}
        self.rates: Values = dict.fromkeys(
            ("fridge", "freezer", "fridge_cool", "freezer_cool")
        )
        # Learned influence of the room temperature for each operating point
        self.corrections: dict[str, float] = {}
        self._door_open: dict[str, bool | None] = {}
        self._door_last: dict[str, bool] = {}
        self._door_opened: dict[str, datetime] = {}
        self._door_calm: dict[str, datetime] = {}
        self._last: datetime | None = None
        self._kwh: float | None = None
        self._kwh_lost: datetime | None = None
        self._phase: Phase | None = None

    # Time ------------------------------------------------------------------
    def advance(self, now: datetime) -> bool:
        """Account for the time until now. Return True if a day was closed."""
        closed = False
        today = now.date()
        if self.start is None:
            self.start = today.isoformat()
        if self.day is None:
            self.day = Day(today.isoformat())
        elif self.day.date < today.isoformat():
            start = date.fromisoformat(self.day.date)
            end = midnight(start + timedelta(days=1), now)
            self._account(end)
            begin = midnight(start, now)
            if self._kwh_lost:
                since = self._kwh_lost
                self.day.kwh_lost_s += elapsed(begin, end) - max(
                    0, elapsed(begin, since)
                )
            self.add_record(self.day.close(elapsed(begin, end)))
            self.day = Day(today.isoformat())
            if end.date() < today:
                # Home Assistant was off for more than a day
                self._last = None
            closed = True
        self._account(now)
        return closed

    def _account(self, until: datetime) -> None:
        day = self.day
        assert day is not None
        since, self._last = self._last, until
        if since is None:
            return
        seconds = elapsed(since, until)
        if not 0 < seconds <= MAX_GAP:
            if seconds:
                self._phase = None
            return
        if self.compressor is not None:
            day.known_s += seconds
            if self.compressor:
                day.running_s += seconds
        if self.room is not None:
            day.room_s += seconds
            day.room_sum += self.room * seconds
        for part in PARTS:
            if (value := self.temps[part]) is not None:
                day.temp_s[part] = day.temp_s.get(part, 0) + seconds
                day.temp_sum[part] = day.temp_sum.get(part, 0) + value * seconds
        if any(state is not None for state in self._door_open.values()):
            day.has_door = True
        if self.door_open:
            day.open_s += seconds
        if self._phase:
            self._follow(self._phase, since, until)
        freezer = self.temps["freezer"]
        if freezer is not None and freezer > DEFROST_TEMPERATURE:
            # Warm food next to the sensor does not count as defrosting
            day.above_zero_s += seconds
            if day.above_zero_s >= DEFROST_SECONDS:
                day.defrosted = True

    # Inputs ----------------------------------------------------------------
    def set_compressor(self, running: bool | None, now: datetime) -> None:
        """Handle a new compressor state."""
        if running == self.compressor:
            return
        previous, self.compressor = self.compressor, running
        if running and previous is False and self.day:
            self.day.starts += 1
        self._measure_speed(now)
        # The beginning of a phase is only known if the state was known before
        self._phase = (
            None if running is None or previous is None else Phase(now, running)
        )

    def set_energy(self, kwh: float | None, now: datetime) -> None:
        """Handle a meter reading."""
        if kwh is None:
            if self._kwh_lost is None:
                self._kwh_lost = now
            return
        # The meter goes on counting during an outage. That energy belongs to today,
        # unless the outage began on another day.
        lost = self._kwh_lost
        known = lost is None or lost.astimezone(now.tzinfo).date() == now.date()
        if self.day and not known:
            self.day.kwh_lost_s += elapsed(midnight(now.date(), now), now)
        if self.day and self._kwh is not None and known:
            step = kwh - self._kwh
            if step > MAX_KWH_STEP:
                # Impossible, so the energy of this day is not known
                self.day.kwh_lost_s = 24 * 3600
            elif step > 0:
                self.day.kwh += step
        self._kwh = kwh
        self._kwh_lost = None

    def forget_meter(self) -> None:
        """Do not compare the next reading with the one of another meter."""
        self._kwh = None

    def set_temperature(self, part: str, value: float | None) -> None:
        """Handle a new inside temperature."""
        self.temps[part] = value
        if value is None or self.day is None:
            return
        self.day.temp_min[part] = min(value, self.day.temp_min.get(part, value))

    @property
    def door_open(self) -> bool:
        """Return if any door is open."""
        return any(self._door_open.values())

    @property
    def door_state(self) -> bool | None:
        """Return if any door is open, or None if it may still be open."""
        if self.door_open:
            return True
        maybe = any(
            state is None and self._door_last.get(part, True)
            for part, state in self._door_open.items()
        )
        return None if maybe else False

    def set_door(self, part: str, is_open: bool | None, now: datetime) -> None:
        """Handle a new door state."""
        previous, self._door_open[part] = self._door_open.get(part), is_open
        if is_open is not None:
            self._door_last[part] = is_open
        if is_open is None or is_open == previous:
            return
        if is_open:
            self._door_opened.setdefault(part, now)
        else:
            was_open = elapsed(self._door_opened.pop(part, now), now)
            # What is left of the openings before, without their basic time
            calm = self._door_calm.get(part, now)
            left = max(elapsed(now, calm) - DOOR_SETTLE, 0)
            settle = DOOR_SETTLE + left + DOOR_SETTLE_PER_OPEN * was_open
            self._door_calm[part] = now + timedelta(
                seconds=min(settle, DOOR_SETTLE_MAX)
            )
        if is_open and previous is not None and self.day:
            if part == SHARED:
                self.day.shared_openings += 1
            elif part == "freezer":
                self.day.freezer_openings += 1
            else:
                self.day.fridge_openings += 1

    # Speed of warming and cooling ------------------------------------------
    def _follow(self, phase: Phase, since: datetime, until: datetime) -> None:
        """Add the temperatures between two moments to a run or a pause."""
        begin = max(elapsed(phase.since, since), phase.settle)
        end = elapsed(phase.since, until)
        if end <= begin:
            return
        for part, slope in list(phase.slopes.items()):
            if (value := self.temps[part]) is None:
                del phase.slopes[part]
            else:
                slope.add((begin + end) / 2 / 3600, value, end - begin)

    def _undisturbed(self, part: str, phase: Phase) -> bool:
        """Return if the inside was calm again before the measurement began."""
        for door in (part, SHARED):
            if self._door_open.get(door):
                return False
            calm = self._door_calm.get(door)
            if calm and elapsed(phase.since, calm) > phase.settle:
                return False
        return True

    def _measure_speed(self, now: datetime) -> None:
        phase = self._phase
        if (
            phase is None
            or self.day is None
            or elapsed(phase.since, now) < phase.settle + phase.length
        ):
            return
        for part, slope in phase.slopes.items():
            if slope.value is None or not self._undisturbed(part, phase):
                continue
            speed = round(-slope.value if phase.running else slope.value, 3)
            if speed <= 0:
                # Food that was put in or taken out outweighs everything else
                continue
            self.rates[f"{part}_cool" if phase.running else part] = speed
            values: list[float] = getattr(
                self.day, f"{part}_{'cools' if phase.running else 'rates'}"
            )
            values.append(speed)

    # Events and controls ---------------------------------------------------
    def _event(self, kind: str, day: str, **details: Any) -> None:
        event = {"type": kind, "date": day, **details}
        self.events = [*self.events, event][-MAX_EVENTS:]
        self.new_events.append(event)

    def new_reference(self, now: datetime) -> None:
        """Discard all references and start learning tomorrow."""
        self.start = now.date().isoformat()
        self.references = {}
        self.corrections = {}
        self.point = "1"
        self.poor_cooling = False
        self._pending = []
        for record in self.records:
            record["point"] = None
        self._event(EVENT_NEW_REFERENCE, self.start)

    # Operating points ------------------------------------------------------
    def add_record(self, record: dict[str, Any]) -> None:
        """Store a finished day and find out to which operating point it belongs."""
        self.records = [*self.records, record][-MAX_RECORDS:]
        if record["defrosted"]:
            if not self._after_defrost(record["date"]):
                self._event(EVENT_DEFROSTED, record["date"])
            self.last_defrost = record["date"]
            # A preliminary reference may have been learned with ice
            self.references = {
                point: entry
                for point, entry in self.references.items()
                if entry.get("final", True)
            }
            self._pending = []
            return
        if self._after_defrost(record["date"]):
            # Still cooling down
            record["valid"] = False
        if self._room_sensor_moved(record):
            record["valid"] = False
        if not record["valid"] or self.start is None or record["date"] <= self.start:
            return
        self._classify(record)
        if self.assess().condition not in (NOTICE, WARNING):
            self._learn_correction(self.point)
        self._freeze_reference()
        self._improve_reference(record["date"])

    def _room_sensor_moved(self, record: dict[str, Any]) -> bool:
        """Return if the room temperature jumped, compared with the last week."""
        rooms = [
            day["room"] for day in self.records[-8:-1] if day.get("room") is not None
        ]
        return (
            len(rooms) >= POINT_CONFIRM_DAYS
            and record["room"] is not None
            and abs(record["room"] - median(rooms)) > UNUSUAL_ROOM_DIFFERENCE
        )

    def _after_defrost(self, day: str) -> bool:
        return self.last_defrost is not None and (
            date.fromisoformat(day) - date.fromisoformat(self.last_defrost)
        ) <= timedelta(days=1)

    def _days(self, point: str) -> list[dict[str, Any]]:
        return [day for day in self.records if day["valid"] and day["point"] == point]

    def _center(self, point: str) -> Values | None:
        if entry := self.references.get(point):
            values: Values = entry["values"]
            return values
        days = self._days(point)
        return _summary(days) if len(days) >= POINT_CONFIRM_DAYS else None

    @staticmethod
    def _shift(record: dict[str, Any], center: Values) -> float:
        """Return how much colder (negative) or warmer the inside has become."""
        shifts = [
            record[key] - center[key]
            for key in ("fridge_min", "freezer_min")
            if record[key] is not None and center[key] is not None
        ]
        if not shifts:
            return 0
        if len(shifts) == 2 and (
            shifts[0] * shifts[1] <= 0 or min(abs(shift) for shift in shifts) < 1
        ):
            # A changed setting affects both compartments
            return 0
        return sum(shifts) / len(shifts)

    # Influence of the room -------------------------------------------------
    def _learn_correction(self, point: str) -> None:
        """Learn how much more energy a warmer room costs at this setting.

        The measured value and the configured one are weighted by how certain they
        are. With few days or a steady room temperature, the configured one wins.
        """
        days = self._days(point)
        if len(days) < CORRECTION_MIN_DAYS:
            self.corrections.pop(point, None)
            return
        usual = median(day["kwh"] for day in days)
        pairs = [
            (day["room"], day["kwh"] / usual)
            for day in days
            if abs(day["kwh"] / usual - 1) < CORRECTION_MAX_DEVIATION
        ]
        room = sum(pair[0] for pair in pairs) / len(pairs)
        kwh = sum(pair[1] for pair in pairs) / len(pairs)
        squares = sum((pair[0] - room) ** 2 for pair in pairs)
        if squares <= 0:
            return
        slope = sum((pair[0] - room) * (pair[1] - kwh) for pair in pairs) / squares
        noise = sum((pair[1] - kwh - slope * (pair[0] - room)) ** 2 for pair in pairs)
        noise = max(noise, 1e-6) / (len(pairs) - 2)
        certain = squares / noise / CORRECTION_SIMILAR_DAYS
        assumed = 1 / CORRECTION_UNCERTAINTY**2
        learned = (slope * certain + self.correction * assumed) / (certain + assumed)
        self.corrections[point] = max(
            0,
            self.correction - CORRECTION_MAX_CHANGE,
            min(self.correction + CORRECTION_MAX_CHANGE, learned),
        )

    @property
    def room_correction(self) -> float:
        """Return the extra consumption per degree that is used now, in percent."""
        return self.corrections.get(self.point, self.correction) * 100

    def _expected(self, metric: str, room: float, center: dict[str, Any]) -> float:
        value: float = center[metric]
        difference: float = max(-5, min(5, room - center["room"]))
        # A high correction must not lead to zero in a cold room
        correction = self.corrections.get(self.point, self.correction)
        return value * max(MIN_FACTOR, 1 + correction * difference)

    def _classify(self, record: dict[str, Any]) -> None:
        center = self._center(self.point)
        shift = self._shift(record, center) if center else 0
        # A hot room can also make the inside warmer
        hot = record["room"] - (center or record)["room"] > MAX_ROOM_DIFFERENCE
        if center is None or abs(shift) < POINT_SHIFT or (shift > 0 and hot):
            # Single days, such as fast cooling, belong to no operating point
            self._pending = []
            self.poor_cooling = False
            record["point"] = self.point
            return
        if self._pending and (self._shift(self._pending[-1], center) > 0) != (
            shift > 0
        ):
            self._pending = []
        self._pending = [*self._pending, record][-POINT_CONFIRM_DAYS:]
        if len(self._pending) < POINT_CONFIRM_DAYS:
            return

        duty = sum(
            day["duty"] / self._expected("duty", day["room"], center)
            for day in self._pending
        ) / len(self._pending)
        if shift > 0 and duty >= POOR_COOLING_DUTY:
            # Runs longer, but gets warmer: this is not the thermostat
            if not self.poor_cooling:
                self._event(EVENT_POOR_COOLING, record["date"], change=round(shift, 1))
            self.poor_cooling = True
            for day in self._pending:
                day["point"] = self.point
            return

        average = _summary(self._pending)
        change = self._shift(average, center) or shift
        known = {
            point: abs(self._shift(average, other))
            for point in {day["point"] for day in self.records if day["point"]}
            if point != self.point and (other := self._center(point))
        }
        if known and min(known.values()) < POINT_SHIFT:
            self.point = min(known, key=known.__getitem__)
        else:
            used = [int(day["point"]) for day in self.records if day["point"]]
            self.point = str(max(used) + 1)
        for day in self._pending:
            day["point"] = self.point
        self._pending = []
        self.poor_cooling = False
        self._event(
            EVENT_COLDER if change < 0 else EVENT_WARMER,
            record["date"],
            change=round(change, 1),
        )

    # Reference -------------------------------------------------------------
    def _freeze_reference(self) -> None:
        """Learn a preliminary reference and replace it when more days are known."""
        entry = self.references.get(self.point)
        if entry and entry.get("final", True):
            return
        days = self._usual(
            [
                day
                for day in self._days(self.point)
                # Days with ice are no good reference
                if self.last_defrost is None or day["date"] > self.last_defrost
            ]
        )
        if entry is None and len(days) >= EARLY_REFERENCE_DAYS:
            self._set_reference(days[:EARLY_REFERENCE_DAYS], final=False)
        elif entry and len(days) >= REFERENCE_DAYS:
            days = days[:REFERENCE_DAYS]
            if self._extra(days[EARLY_REFERENCE_DAYS:], entry["values"]) < self.warning:
                self._set_reference(days, final=True)
            else:
                # Do not learn a fault that began in the meantime
                entry["final"] = True

    @staticmethod
    def _usual(days: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Leave out days with a very long open door or a moved room sensor."""
        if not days:
            return days
        longest = max(
            UNUSUAL_OPEN_MINUTES,
            3 * median(day.get("open_minutes") or 0 for day in days),
        )
        room = median(day["room"] for day in days)
        return [
            day
            for day in days
            if (day.get("open_minutes") or 0) <= longest
            and abs(day["room"] - room) <= UNUSUAL_ROOM_DIFFERENCE
        ]

    def _set_reference(self, days: list[dict[str, Any]], *, final: bool) -> None:
        self.references[self.point] = {
            "since": days[EARLY_REFERENCE_DAYS - 1]["date"],
            "until": days[-1]["date"],
            "final": final,
            "values": _summary(days),
        }

    def _after(self, day: str) -> list[dict[str, Any]]:
        """Return the valid days after a day and after the last defrosting."""
        start = max(day, self.last_defrost or "")
        return [record for record in self._days(self.point) if record["date"] > start]

    def _extra(self, days: list[dict[str, Any]], ref: dict[str, Any]) -> float:
        ratios = [
            day["kwh"] / self._expected("kwh", day["room"], ref) - 1 for day in days
        ]
        # The median ignores single unusual days
        return round(float(median(ratios)) * 100, 1)

    def _improve_reference(self, today: str) -> None:
        """Use a better reference if nothing else explains the lower consumption."""
        if self.point not in self.references:
            return
        entry = self.references[self.point]
        if not entry.get("final", True):
            return
        days = self._after(entry["until"])[-REFERENCE_DAYS:]
        ref = entry["values"]
        if len(days) < REFERENCE_DAYS:
            return
        extra = self._extra(days, ref)
        # The room correction is only an estimate, so stay close to the reference
        if any(abs(day["room"] - ref["room"]) > BETTER_ROOM_DIFFERENCE for day in days):
            return
        if any(
            self._extra(week, ref) > -BETTER
            for week in (days[:COMPARE_DAYS], days[COMPARE_DAYS:])
        ):
            return
        current = _summary(days)
        change = _changes(current, ref)
        openings = change["openings"]
        warmer = [
            current[key] - ref[key]
            for key in ("fridge_mean", "freezer_mean")
            if current[key] is not None and ref[key] is not None
        ]
        if (
            openings is None
            or openings < BETTER_MIN_OPENINGS
            or (change["open_minutes"] or 0) < 2 * BETTER_MIN_OPENINGS
            or not warmer
            or max(warmer) > BETTER_MAX_WARMER
        ):
            return
        self._set_reference(days, final=True)
        self._event(EVENT_IMPROVED, today, change=extra)

    # Assessment ------------------------------------------------------------
    @staticmethod
    def _door_explains(current: Values, ref: Values, change: dict[str, Any]) -> bool:
        if (change["openings"] or 0) >= DOOR_MORE_OPENINGS:
            return True
        extra = (current.get("open_minutes") or 0) - (ref.get("open_minutes") or 0)
        return (change["open_minutes"] or 0) >= DOOR_LONGER_OPEN and (
            extra >= DOOR_MIN_EXTRA_MINUTES
        )

    @staticmethod
    def _total(values: Values, part: str) -> float | None:
        """Return the speed of warming and cooling together."""
        warming, cooling = values.get(f"{part}_rate"), values.get(f"{part}_cool")
        if warming is None:
            return None
        if cooling is not None:
            return warming + cooling
        # Not measured, for example because the runs are too short. What a
        # compartment gains during the pauses, it loses during the runs.
        return warming / (values["duty"] or 100) * 100

    def _fault(self, current: Values, ref: Values, change: dict[str, Any]) -> str:
        """Find out whether more heat enters or the cooling has become weaker."""
        seals = {"fridge": CAUSE_FRIDGE_SEAL, "freezer": CAUSE_FREEZER_SEAL}
        if any(
            (ref.get(f"{part}_cool") is None) != (current.get(f"{part}_cool") is None)
            for part in PARTS
        ):
            # Compare like with like: older references do not know the cooling
            ref, current = (
                {**values, "fridge_cool": None, "freezer_cool": None}
                for values in (ref, current)
            )
        totals: dict[str, float] = {}
        warmings: dict[str, float] = {}
        for part in PARTS:
            before, now = self._total(ref, part), self._total(current, part)
            if not before or now is None or change[f"{part}_rate"] is None:
                continue
            totals[part] = (now / before - 1) * 100
            # A warmer room or a colder inside also lets in more heat
            gaps = [
                (values["room"] or 0) - (values[f"{part}_mean"] or 0)
                for values in (ref, current)
            ]
            warmings[part] = change[f"{part}_rate"]
            if min(gaps) > 0:
                warmings[part] = (warmings[part] + 100) * gaps[0] / gaps[1] - 100
        if warmings and max(warmings.values()) >= SEAL_WARMING:
            part = max(warmings, key=warmings.__getitem__)
            others = [value for key, value in warmings.items() if key != part]
            if totals[part] <= MORE_COOLING and all(
                value <= SEAL_ONLY_ONE * warmings[part] for value in others
            ):
                return seals[part]
            # Less food explains at least a part of it
            return CAUSE_UNCLEAR
        if (change["watts"] or 0) >= MORE_POWER:
            # The condenser gets rid of its heat less easily
            return CAUSE_ICE
        known = any(ref.get(f"{part}_rate") is not None for part in PARTS)
        if known and not any(total <= CAPACITY_LOSS for total in totals.values()):
            # Not weaker, or the pauses have become too short to measure it
            return CAUSE_UNCLEAR
        freezer = [values.get("freezer_mean") for values in (ref, current)]
        if (
            totals
            and (change["watts"] or 0) <= LESS_POWER
            # A colder freezer also lowers the power
            and freezer[0] is not None
            and freezer[1] is not None
            and freezer[1] >= freezer[0] - SAME_FREEZER
        ):
            return CAUSE_LESS_REFRIGERANT
        return CAUSE_ICE

    def trend(self) -> dict[str, Any] | None:
        """Compare the last weeks with those a year ago, or the first ones known."""
        days = self._days(self.point)
        recent = days[-TREND_DAYS:]
        if len(recent) < TREND_MIN_DAYS:
            return None
        room = float(median(day["room"] for day in recent))
        last = date.fromisoformat(recent[-1]["date"])

        def age(day: dict[str, Any]) -> int:
            return (last - date.fromisoformat(day["date"])).days

        old = [
            day
            for day in days
            if age(day) - age(recent[0]) >= TREND_MIN_SPAN
            and abs(day["room"] - room) <= MAX_ROOM_DIFFERENCE
        ]
        old = sorted(old, key=lambda day: abs(age(day) - TREND_SPAN))[:TREND_DAYS]
        if len(old) < TREND_MIN_DAYS:
            return None
        center = {"kwh": 1.0, "room": room}
        before, now = (
            median(
                day["kwh"] / self._expected("kwh", day["room"], center) for day in group
            )
            for group in (old, recent)
        )
        return {
            "change": round((now / before - 1) * 100, 1),
            "since": sorted(day["date"] for day in old)[len(old) // 2],
        }

    def assess(self) -> Assessment:
        """Compare the latest valid days with the reference."""
        entry = self.references.get(self.point)
        if self.poor_cooling:
            return Assessment(
                WARNING,
                CAUSE_POOR_COOLING,
                days=REFERENCE_DAYS if entry else 0,
                reference=entry["values"] if entry else None,
            )
        if entry is None:
            days = [
                day
                for day in self._days(self.point)
                if self.last_defrost is None or day["date"] > self.last_defrost
            ]
            return Assessment(
                LEARNING, days=min(len(self._usual(days)), REFERENCE_DAYS)
            )
        ref = entry["values"]
        recent = self._after(entry.get("since", entry["until"]))
        if entry.get("final", True):
            later = len(self._after(entry["until"]))
            count = REFERENCE_DAYS + min(later, COMPARE_DAYS)
        else:
            later = 0
            count = EARLY_REFERENCE_DAYS + min(len(recent), COMPARE_DAYS)
        if len(recent) < EARLY_COMPARE_DAYS:
            return Assessment(LEARNING, days=count, reference=ref)
        recent = recent[-COMPARE_DAYS:]
        preliminary = later < COMPARE_DAYS

        current = _summary(recent)
        extra = self._extra(recent, ref)
        change = _changes(current, ref)
        if abs(current["room"] - ref["room"]) > MAX_ROOM_DIFFERENCE:
            condition = ROOM_OUT_OF_RANGE
        elif extra >= self.warning:
            condition = WARNING
        elif extra >= self.notice:
            condition = NOTICE
        elif extra <= -BETTER:
            condition = BETTER_THAN_REFERENCE
        else:
            condition = GOOD

        cause = CAUSE_NONE
        if condition in (NOTICE, WARNING):
            if self._door_explains(current, ref, change):
                cause = CAUSE_DOOR
            else:
                cause = self._fault(current, ref, change)
        return Assessment(
            condition, cause, extra, count, preliminary, ref, current, change
        )

    # Storage ---------------------------------------------------------------
    def dump(self) -> dict[str, Any]:
        """Return the state as a JSON serializable dict."""
        return {
            "records": self.records,
            "references": self.references,
            "start": self.start,
            "point": self.point,
            "last_defrost": self.last_defrost,
            "poor_cooling": self.poor_cooling,
            "pending": [day["date"] for day in self._pending],
            "events": self.events,
            "day": asdict(self.day) if self.day else None,
            "saved": self._last.isoformat() if self._last else None,
            "kwh": self._kwh,
            "rates": self.rates,
            "corrections": self.corrections,
        }

    def load(self, data: dict[str, Any]) -> None:
        """Restore a saved state."""
        self.records = data["records"]
        self.references = data["references"]
        self.start = data["start"]
        self.point = data["point"]
        self.last_defrost = data["last_defrost"]
        self.poor_cooling = data["poor_cooling"]
        self._pending = [day for day in self.records if day["date"] in data["pending"]]
        self.events = data["events"]
        if data["day"]:
            # Fields of another version must not prevent loading
            known = {item.name for item in fields(Day)}
            self.day = Day(**{k: v for k, v in data["day"].items() if k in known})
        self.rates.update(data["rates"])
        if "corrections" in data:
            self.corrections = data["corrections"]
        else:
            # Stored by a version that did not learn it
            for point in {day["point"] for day in self.records if day["point"]}:
                self._learn_correction(point)
        if data["saved"]:
            # The time while Home Assistant was off counts as an outage
            self._kwh = data["kwh"]
            self._kwh_lost = datetime.fromisoformat(data["saved"])
