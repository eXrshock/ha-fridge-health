"""Calculation logic, independent of Home Assistant.

A day is summed up continuously (Day) and stored as a record at midnight. The
assessment compares the latest valid days with a fixed reference that was
learned at the same thermostat level.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

REFERENCE_DAYS = 14
COMPARE_DAYS = 7
MAX_ROOM_DIFFERENCE = 3.0
MIN_COVERAGE = 0.9
MAX_GAP = 3600
PAUSE_SETTLE = 45 * 60
PAUSE_MIN_LENGTH = 30 * 60
MAX_RECORDS = 800

NO_REFERENCE = "no_reference"
LEARNING = "learning"
GOOD = "good"
NOTICE = "notice"
WARNING = "warning"
ROOM_OUT_OF_RANGE = "room_out_of_range"
CONDITIONS = [NO_REFERENCE, LEARNING, GOOD, NOTICE, WARNING, ROOM_OUT_OF_RANGE]

CAUSE_NONE = "none"
CAUSE_DOOR = "door_opened_more"
CAUSE_FRIDGE_SEAL = "fridge_seal"
CAUSE_FREEZER_SEAL = "freezer_seal"
CAUSE_ICE = "ice_or_condenser"
CAUSES = [CAUSE_NONE, CAUSE_DOOR, CAUSE_FRIDGE_SEAL, CAUSE_FREEZER_SEAL, CAUSE_ICE]

METRICS = ("kwh", "room", "duty", "watts", "openings", "freezer_rate", "fridge_rate")


def mean(values: list[float | None]) -> float | None:
    """Return the mean, ignoring missing values."""
    known = [value for value in values if value is not None]
    return sum(known) / len(known) if known else None


def elapsed(start: datetime, end: datetime) -> float:
    """Return real seconds between two datetimes, also across DST changes."""
    return end.timestamp() - start.timestamp()


def midnight(day: date, like: datetime) -> datetime:
    """Return the local midnight at which a day starts."""
    return datetime.combine(day, datetime.min.time(), like.tzinfo)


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
    levels: list[str] = field(default_factory=list)
    boost: bool = False
    freezer_rates: list[float] = field(default_factory=list)
    fridge_rates: list[float] = field(default_factory=list)

    def close(self, length_s: float) -> dict[str, Any]:
        """Turn the totals into a record."""
        hours = self.running_s / 3600
        valid = (
            self.known_s >= MIN_COVERAGE * length_s
            and self.room_s >= MIN_COVERAGE * length_s
            and self.running_s > 0
            and self.kwh > 0
            and not self.boost
            and len(self.levels) == 1
        )
        return {
            "date": self.date,
            "valid": valid,
            "level": self.levels[0] if len(self.levels) == 1 else None,
            "boost": self.boost,
            "kwh": round(self.kwh, 4),
            "room": round(self.room_sum / self.room_s, 2) if self.room_s else None,
            "duty": round(self.running_s / self.known_s * 100, 2)
            if self.known_s
            else None,
            "watts": round(self.kwh * 1000 / hours, 1) if hours else None,
            "starts": self.starts,
            "openings": self.fridge_openings + self.freezer_openings,
            "freezer_rate": mean(self.freezer_rates),
            "fridge_rate": mean(self.fridge_rates),
        }


@dataclass
class Assessment:
    """Result of the comparison with the reference."""

    condition: str = NO_REFERENCE
    cause: str = CAUSE_NONE
    extra_consumption: float | None = None
    days: int = 0
    reference: dict[str, float | None] | None = None
    current: dict[str, float | None] | None = None
    change: dict[str, int | None] = field(default_factory=dict)

    @property
    def progress(self) -> int:
        """Return the learning progress in percent."""
        return round(self.days / (REFERENCE_DAYS + COMPARE_DAYS) * 100)


def _summary(days: list[dict[str, Any]]) -> dict[str, float | None]:
    return {metric: mean([day.get(metric) for day in days]) for metric in METRICS}


class Calculator:
    """Collects daily values and assesses them."""

    def __init__(
        self,
        level: str,
        *,
        notice: float = 15,
        warning: float = 30,
        correction: float = 9,
    ) -> None:
        """Initialize the calculator."""
        self.level = level
        self.notice = notice
        self.warning = warning
        self.correction = correction / 100
        self.records: list[dict[str, Any]] = []
        self.references: dict[str, dict[str, Any]] = {}
        self.reference_start: str | None = None
        self.boost_until: datetime | None = None
        self.day: Day | None = None

        self.compressor: bool | None = None
        self.room: float | None = None
        self.temps: dict[str, float | None] = {"fridge": None, "freezer": None}
        self.rates: dict[str, float | None] = {"fridge": None, "freezer": None}
        self._door_open: dict[str, bool | None] = {"fridge": None, "freezer": None}
        self._door_changed: dict[str, datetime] = {}
        self._last: datetime | None = None
        self._kwh: float | None = None
        self._kwh_lost: datetime | None = None
        self._pause_since: datetime | None = None
        self._pause_start: tuple[datetime, dict[str, float | None]] | None = None

    # Time ------------------------------------------------------------------
    def advance(self, now: datetime) -> bool:
        """Account for the time until now. Return True if a day was closed."""
        closed = False
        today = now.date()
        if self.day is None:
            self.day = Day(today.isoformat())
        elif self.day.date < today.isoformat():
            start = date.fromisoformat(self.day.date)
            end = midnight(start + timedelta(days=1), now)
            self._account(end)
            self.records.append(self.day.close(elapsed(midnight(start, now), end)))
            self.records = self.records[-MAX_RECORDS:]
            self._freeze_reference()
            self.day = Day(today.isoformat())
            if end.date() < today:
                # Home Assistant was off for more than a day
                self._last = None
            closed = True
        self._account(now)
        if (
            self._pause_since
            and self._pause_start is None
            and elapsed(self._pause_since, now) >= PAUSE_SETTLE
        ):
            self._pause_start = (now, dict(self.temps))
        return closed

    def _account(self, until: datetime) -> None:
        day = self.day
        assert day is not None
        since, self._last = self._last, until
        if self.boost_active(since or until):
            day.boost = True
        if self.level not in day.levels:
            day.levels.append(self.level)
        if since is None:
            return
        seconds = elapsed(since, until)
        if not 0 < seconds <= MAX_GAP:
            return
        if self.compressor is not None:
            day.known_s += seconds
            if self.compressor:
                day.running_s += seconds
        if self.room is not None:
            day.room_s += seconds
            day.room_sum += self.room * seconds

    # Inputs ----------------------------------------------------------------
    def set_compressor(self, running: bool | None, now: datetime) -> None:
        """Handle a new compressor state."""
        if running == self.compressor:
            return
        previous, self.compressor = self.compressor, running
        if running and previous is False:
            if self.day:
                self.day.starts += 1
            self._measure_rates(now)
        self._pause_start = None
        self._pause_since = now if running is False and previous else None

    def set_energy(self, kwh: float | None, now: datetime) -> None:
        """Handle a meter reading. Jumps after long outages are not counted."""
        if kwh is None:
            if self._kwh_lost is None:
                self._kwh_lost = now
            return
        outage = elapsed(self._kwh_lost, now) if self._kwh_lost else 0
        if (
            self.day
            and self._kwh is not None
            and kwh > self._kwh
            and outage <= MAX_GAP
        ):
            self.day.kwh += kwh - self._kwh
        self._kwh = kwh
        self._kwh_lost = None

    def set_door(self, part: str, is_open: bool | None, now: datetime) -> None:
        """Handle a new door state."""
        previous, self._door_open[part] = self._door_open[part], is_open
        if is_open is None or is_open == previous:
            return
        self._door_changed[part] = now
        if is_open and previous is not None and self.day:
            if part == "freezer":
                self.day.freezer_openings += 1
            else:
                self.day.fridge_openings += 1

    # Warming while the compressor is off -----------------------------------
    def _stayed_closed(self, part: str) -> bool:
        if self._door_open[part]:
            return False
        changed = self._door_changed.get(part)
        return not (changed and self._pause_since and changed >= self._pause_since)

    def _measure_rates(self, now: datetime) -> None:
        if (
            not self._pause_start
            or elapsed(self._pause_start[0], now) < PAUSE_MIN_LENGTH
        ):
            return
        start, before = self._pause_start
        hours = elapsed(start, now) / 3600
        for part, rates in (
            ("fridge", self.day.fridge_rates if self.day else []),
            ("freezer", self.day.freezer_rates if self.day else []),
        ):
            old, new = before[part], self.temps[part]
            if old is None or new is None or not self._stayed_closed(part):
                continue
            self.rates[part] = round((new - old) / hours, 2)
            rates.append(self.rates[part])

    # Controls --------------------------------------------------------------
    def boost_active(self, now: datetime) -> bool:
        """Return if fast cooling is active."""
        return self.boost_until is not None and now < self.boost_until

    def set_boost(self, until: datetime | None) -> None:
        """Start or stop fast cooling. The current day is not assessed."""
        self.boost_until = until
        if until and self.day:
            self.day.boost = True

    def set_level(self, level: str) -> None:
        """Change the thermostat level. The current day is not assessed."""
        self.level = level
        if self.day and level not in self.day.levels:
            self.day.levels.append(level)

    def new_reference(self, now: datetime) -> None:
        """Discard all references and start learning tomorrow."""
        self.reference_start = now.date().isoformat()
        self.references = {}

    # Assessment ------------------------------------------------------------
    def _valid_days(self) -> list[dict[str, Any]]:
        if self.reference_start is None:
            return []
        return [
            day
            for day in self.records
            if day["valid"]
            and day["level"] == self.level
            and day["date"] > self.reference_start
        ]

    def _freeze_reference(self) -> None:
        if self.level in self.references:
            return
        days = self._valid_days()
        if len(days) >= REFERENCE_DAYS:
            days = days[:REFERENCE_DAYS]
            self.references[self.level] = {
                "until": days[-1]["date"],
                "values": _summary(days),
            }

    def assess(self) -> Assessment:
        """Compare the latest valid days with the reference."""
        if self.reference_start is None:
            return Assessment()
        days = self._valid_days()
        entry = self.references.get(self.level)
        if entry is None:
            return Assessment(LEARNING, days=min(len(days), REFERENCE_DAYS))
        ref = entry["values"]
        recent = [day for day in days if day["date"] > entry["until"]][-COMPARE_DAYS:]
        count = REFERENCE_DAYS + len(recent)
        if len(recent) < COMPARE_DAYS:
            return Assessment(LEARNING, days=count, reference=ref)

        current = _summary(recent)
        ratios = []
        for day in recent:
            difference = max(-5, min(5, day["room"] - ref["room"]))
            expected = ref["kwh"] * (1 + self.correction * difference)
            ratios.append(day["kwh"] / expected - 1)
        extra = round(sum(ratios) / len(ratios) * 100, 1)
        change = {
            metric: round((current[metric] / ref[metric] - 1) * 100)
            if ref[metric] and ref[metric] > 0 and current[metric] is not None
            else None
            for metric in METRICS
            if metric != "room"
        }

        if abs(current["room"] - ref["room"]) > MAX_ROOM_DIFFERENCE:
            condition = ROOM_OUT_OF_RANGE
        elif extra >= self.warning:
            condition = WARNING
        elif extra >= self.notice:
            condition = NOTICE
        else:
            condition = GOOD

        cause = CAUSE_NONE
        if condition in (NOTICE, WARNING):
            if (change["openings"] or 0) >= 30:
                cause = CAUSE_DOOR
            elif (change["fridge_rate"] or 0) >= 25:
                cause = CAUSE_FRIDGE_SEAL
            elif (change["freezer_rate"] or 0) >= 25:
                cause = CAUSE_FREEZER_SEAL
            else:
                cause = CAUSE_ICE
        return Assessment(condition, cause, extra, count, ref, current, change)

    # Storage ---------------------------------------------------------------
    def dump(self) -> dict[str, Any]:
        """Return the state as a JSON serializable dict."""
        return {
            "level": self.level,
            "records": self.records,
            "references": self.references,
            "reference_start": self.reference_start,
            "boost_until": self.boost_until.isoformat() if self.boost_until else None,
            "day": asdict(self.day) if self.day else None,
            "saved": self._last.isoformat() if self._last else None,
            "kwh": self._kwh,
            "rates": self.rates,
        }

    def load(self, data: dict[str, Any]) -> None:
        """Restore a saved state."""
        self.level = data["level"]
        self.records = data["records"]
        self.references = data["references"]
        self.reference_start = data["reference_start"]
        if data["boost_until"]:
            self.boost_until = datetime.fromisoformat(data["boost_until"])
        if data["day"]:
            self.day = Day(**data["day"])
        self.rates = data["rates"]
        if data["saved"]:
            # The time while Home Assistant was off counts as an outage
            self._kwh = data["kwh"]
            self._kwh_lost = datetime.fromisoformat(data["saved"])
