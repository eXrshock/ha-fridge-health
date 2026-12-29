"""Connects the source entities with the calculation."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
import logging
from math import isfinite
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_UNIT_OF_MEASUREMENT,
    EVENT_HOMEASSISTANT_FINAL_WRITE,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTemperature,
)
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_change,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import (
    BaseUnitConverter,
    EnergyConverter,
    PowerConverter,
    TemperatureConverter,
)

from .const import (
    ALERT_CONDITION,
    ALERT_DOOR,
    ALERT_INFO,
    ALERT_SENSOR,
    ALERT_WARM,
    CONF_ALERTS,
    CONF_CORRECTION,
    CONF_DOOR_MINUTES,
    CONF_ENERGY,
    CONF_FREEZER_DOOR,
    CONF_FREEZER_LIMIT,
    CONF_FREEZER_TEMP,
    CONF_FRIDGE_DOOR,
    CONF_FRIDGE_LIMIT,
    CONF_FRIDGE_TEMP,
    CONF_NOTICE,
    CONF_NOTIFY,
    CONF_POWER,
    CONF_ROOM,
    CONF_SENSOR_MINUTES,
    CONF_SHARED_DOOR,
    CONF_THRESHOLD,
    CONF_WARM_MINUTES,
    CONF_WARNING,
    DEFAULTS,
    DOMAIN,
)
from .logic import (
    BETTER_THAN_REFERENCE,
    EVENT_COLDER,
    EVENT_DEFROSTED,
    EVENT_IMPROVED,
    EVENT_POOR_COOLING,
    EVENT_WARMER,
    GOOD,
    NOTICE,
    SHARED,
    WARNING,
    Assessment,
    Calculator,
    elapsed,
)

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 2
SAVE_EVERY_MINUTES = 15
# Give other integrations time to start
MISSING_AFTER_MINUTES = 60

SOURCES = (
    CONF_POWER,
    CONF_ENERGY,
    CONF_ROOM,
    CONF_FRIDGE_TEMP,
    CONF_FREEZER_TEMP,
    CONF_FRIDGE_DOOR,
    CONF_FREEZER_DOOR,
    CONF_SHARED_DOOR,
)

# What does not work while a sensor is not reachable
SENSOR_EFFECTS = {
    "sensor_warm": (CONF_FRIDGE_TEMP, CONF_FREEZER_TEMP),
    "sensor_door": (CONF_FRIDGE_DOOR, CONF_FREEZER_DOOR, CONF_SHARED_DOOR),
    "sensor_energy": (CONF_POWER, CONF_ENERGY, CONF_ROOM),
}

ALERT_SOURCES = {
    "door": (CONF_FRIDGE_DOOR, CONF_FREEZER_DOOR, CONF_SHARED_DOOR),
    "fridge_warm": (CONF_FRIDGE_TEMP,),
    "freezer_warm": (CONF_FREEZER_TEMP,),
}

# A temperature sensor with an empty battery can keep its last value forever
TEMPERATURES = {CONF_ROOM, CONF_FRIDGE_TEMP, CONF_FREEZER_TEMP}
SILENT_AFTER_HOURS = 12

# A message comes again only if the consumption was this much below the notice
NOTICE_HYSTERESIS = 5
SEVERITY = {GOOD: 0, NOTICE: 1, WARNING: 2}

MESSAGES = {
    "en": {
        NOTICE: "Notice",
        WARNING: "Warning",
        "text": "Uses {extra} % more energy than normal. Possible cause: {cause}",
        "door_opened_more": "door is opened more often or longer",
        "fridge_seal": "check the fridge door seal",
        "freezer_seal": "check the freezer door seal",
        "ice_or_condenser": "ice in the freezer or a dirty condenser",
        "ice_or_refrigerant": "a lot of ice or too little refrigerant",
        "unclear": "not clear",
        "info": "Info",
        "preliminary": ". This is not final yet.",
        "door": "Door is open",
        "door_text": "The door has been open for {minutes} minutes.",
        "fridge_warm": "Fridge too warm",
        "freezer_warm": "Freezer too warm",
        "warm_text": "It has been warmer than {limit} °C inside for {minutes} minutes, "
        "now {value} °C.",
        "warm_defrost": " This is normal while defrosting.",
        "sensor": "Sensor not reachable",
        "sensor_warm": "A compartment that is too warm cannot be detected.",
        "sensor_door": "An open door cannot be detected.",
        "sensor_energy": "The consumption is not assessed.",
        "poor_cooling": "The compressor runs longer, but it gets warmer inside. "
        "Please check the appliance and the food.",
        EVENT_COLDER: "It is now about {change} °C colder inside. Was the thermostat "
        "turned up? This setting gets its own normal value.",
        EVENT_WARMER: "It is now about {change} °C warmer inside. Was the thermostat "
        "turned down? If not, please check the appliance.",
        EVENT_IMPROVED: "Uses {change} % less energy than before. This is the new "
        "normal value.",
    },
    "de": {
        NOTICE: "Hinweis",
        WARNING: "Warnung",
        "text": "Benötigt {extra} % mehr Energie als normal. Mögliche Ursache: {cause}",
        "door_opened_more": "Tür ist öfter oder länger offen",
        "fridge_seal": "Dichtung am Kühlfach prüfen",
        "freezer_seal": "Dichtung am Eisfach prüfen",
        "ice_or_condenser": "Eis im Eisfach oder Kühlkörper verschmutzt",
        "ice_or_refrigerant": "viel Eis oder zu wenig Kältemittel",
        "unclear": "nicht eindeutig",
        "info": "Info",
        "preliminary": ". Das ist noch nicht endgültig.",
        "door": "Tür steht offen",
        "door_text": "Die Tür ist seit {minutes} Minuten offen.",
        "fridge_warm": "Kühlfach zu warm",
        "freezer_warm": "Eisfach zu warm",
        "warm_text": "Innen ist es seit {minutes} Minuten wärmer als {limit} °C, "
        "jetzt {value} °C.",
        "warm_defrost": " Beim Abtauen ist das normal.",
        "sensor": "Sensor nicht erreichbar",
        "sensor_warm": "Ein zu warmes Fach kann nicht erkannt werden.",
        "sensor_door": "Eine offene Tür kann nicht erkannt werden.",
        "sensor_energy": "Der Verbrauch wird nicht bewertet.",
        "poor_cooling": "Der Kompressor läuft länger, trotzdem wird es innen wärmer. "
        "Bitte Gerät und Lebensmittel prüfen.",
        EVENT_COLDER: "Innen ist es jetzt etwa {change} °C kälter. Wurde der Regler "
        "höher gestellt? Diese Einstellung bekommt einen eigenen Normalwert.",
        EVENT_WARMER: "Innen ist es jetzt etwa {change} °C wärmer. Wurde der Regler "
        "niedriger gestellt? Falls nicht, bitte das Gerät prüfen.",
        EVENT_IMPROVED: "Benötigt {change} % weniger Energie als bisher. Das ist ab "
        "jetzt der neue Normalwert.",
    },
}


def _above(value: float | None, limit: float) -> bool | None:
    return None if value is None else value > limit


type FridgeConfigEntry = ConfigEntry[FridgeMonitor]


def get_store(hass: HomeAssistant, entry_id: str) -> FridgeStore:
    """Return the storage of a config entry."""
    return FridgeStore(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}")


class FridgeStore(Store[dict[str, Any]]):
    """Storage of one appliance."""

    async def _async_migrate_func(
        self, old_major_version: int, old_minor_version: int, old_data: dict[str, Any]
    ) -> dict[str, Any]:
        """Start again, because version 1 did not store inside temperatures."""
        return {}


class FridgeMonitor:
    """Watches one appliance."""

    def __init__(self, hass: HomeAssistant, entry: FridgeConfigEntry) -> None:
        """Initialize the monitor."""
        self.hass = hass
        self.entry = entry
        self.options = {**DEFAULTS, **entry.options}
        self.calc = Calculator(
            notice=self.options[CONF_NOTICE],
            warning=self.options[CONF_WARNING],
            correction=self.options[CONF_CORRECTION],
        )
        self.result = Assessment()
        self.trend: dict[str, Any] | None = None
        self._notified = GOOD
        self._store = get_store(hass, entry.entry_id)
        # Kept, because the entry already has the new sensors when it is reloaded
        self._meter: str = entry.data[CONF_ENERGY]
        self._listeners: set[Callable[[], None]] = set()
        self._unavailable: set[str] = set()
        self._missing: dict[str, int] = {}
        self._alert_since: dict[str, datetime] = {}
        self.alerts: set[str] = set()
        self._unreachable_since: dict[str, datetime] = {}
        self.unreachable: list[str] = []

    async def async_start(self) -> None:
        """Load saved data and start listening."""
        if data := await self._store.async_load():
            self.calc.load(data["calculator"])
            self._notified = data["notified"]
            self.alerts = set(data.get("alerts", []))
            self.unreachable = data.get("unreachable", [])
            if data.get("meter", self._meter) != self._meter:
                self.calc.forget_meter()
            for alert, sources in ALERT_SOURCES.items():
                if alert in self.alerts and not any(map(self.entry.data.get, sources)):
                    # The sensor was removed, so the alert would never end
                    self.alerts.discard(alert)
                    self._notify(alert, None, "clear_notification", "", "")
        now = dt_util.now()
        # Close a day that ended while Home Assistant was off
        self.calc.advance(now)
        entities: dict[str, list[str]] = {}
        for key in SOURCES:
            if entity_id := self.entry.data.get(key):
                entities.setdefault(entity_id, []).append(key)
                self._read(key, now)
        self.result = self.calc.assess()
        self.trend = self.calc.trend()

        @callback
        def _state_changed(event: Event[EventStateChangedData]) -> None:
            moment = dt_util.now()
            closed = self.calc.advance(moment)
            for key in entities[event.data["entity_id"]]:
                self._read(key, moment)
            if closed:
                self._assess()
            self._check_alerts(moment)
            if self.unreachable:
                self._check_sensors(entities, moment)
            self._update_entities()

        @callback
        def _tick(_: datetime) -> None:
            moment = dt_util.now()
            if self.calc.advance(moment):
                self._assess()
            if moment.minute % SAVE_EVERY_MINUTES == 0:
                self.async_save()
            for entity_id in entities:
                self._check_missing(entity_id)
            self._check_alerts(moment)
            self._check_sensors(entities, moment)
            self._update_entities()

        async def _final_write(_: Event) -> None:
            # A delayed save would come too late now
            self.calc.advance(dt_util.now())
            await self._store.async_save(self._data())

        for remove in (
            async_track_state_change_event(self.hass, list(entities), _state_changed),
            async_track_time_change(self.hass, _tick, second=0),
            self.hass.bus.async_listen(EVENT_HOMEASSISTANT_FINAL_WRITE, _final_write),
        ):
            self.entry.async_on_unload(remove)

    async def async_stop(self) -> None:
        """Save the data when the entry is unloaded."""
        for entity_id in self._missing:
            ir.async_delete_issue(
                self.hass, DOMAIN, f"missing_{self.entry.entry_id}_{entity_id}"
            )
        self.calc.advance(dt_util.now())
        await self._store.async_save(self._data())

    def _data(self) -> dict[str, Any]:
        return {
            "calculator": self.calc.dump(),
            "notified": self._notified,
            "meter": self._meter,
            "alerts": sorted(self.alerts),
            "unreachable": self.unreachable,
        }

    @callback
    def async_save(self) -> None:
        """Save shortly, so that several changes end up in one write."""
        self._store.async_delay_save(self._data, 1)

    # Reading ---------------------------------------------------------------
    def _number(
        self, key: str, converter: type[BaseUnitConverter], unit: str
    ) -> float | None:
        state = self.hass.states.get(self.entry.data[key])
        if state is None:
            return None
        try:
            value = converter.convert(
                float(state.state),
                state.attributes.get(ATTR_UNIT_OF_MEASUREMENT, unit),
                unit,
            )
        except (ValueError, TypeError, HomeAssistantError):
            return None
        return value if isfinite(value) else None

    def _door(self, key: str) -> bool | None:
        state = self.hass.states.get(self.entry.data[key])
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        return state.state == STATE_ON

    def _log_availability(self, entity_id: str) -> None:
        """Log once when a sensor becomes unavailable and once when it is back."""
        state = self.hass.states.get(entity_id)
        available = state is not None and state.state != STATE_UNAVAILABLE
        if not available and entity_id not in self._unavailable:
            self._unavailable.add(entity_id)
            _LOGGER.info("%s: %s is unavailable", self.entry.title, entity_id)
        elif available and entity_id in self._unavailable:
            self._unavailable.discard(entity_id)
            _LOGGER.info("%s: %s is available again", self.entry.title, entity_id)

    @callback
    def _check_missing(self, entity_id: str) -> None:
        """Create a repair issue if a sensor does not exist any more."""
        issue_id = f"missing_{self.entry.entry_id}_{entity_id}"
        if self.hass.states.get(entity_id) is not None:
            if self._missing.pop(entity_id, 0) >= MISSING_AFTER_MINUTES:
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        self._missing[entity_id] = self._missing.get(entity_id, 0) + 1
        if self._missing[entity_id] == MISSING_AFTER_MINUTES:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="missing_sensor",
                translation_placeholders={
                    "name": self.entry.title,
                    "entity_id": entity_id,
                },
            )

    def _read(self, key: str, now: datetime) -> None:
        self._log_availability(self.entry.data[key])
        if key == CONF_POWER:
            watts = self._number(key, PowerConverter, UnitOfPower.WATT)
            running = None if watts is None else watts > self.options[CONF_THRESHOLD]
            self.calc.set_compressor(running, now)
        elif key == CONF_ENERGY:
            kwh = self._number(key, EnergyConverter, UnitOfEnergy.KILO_WATT_HOUR)
            self.calc.set_energy(kwh, now)
        elif key == CONF_FRIDGE_DOOR:
            self.calc.set_door("fridge", self._door(key), now)
        elif key == CONF_FREEZER_DOOR:
            self.calc.set_door("freezer", self._door(key), now)
        elif key == CONF_SHARED_DOOR:
            self.calc.set_door(SHARED, self._door(key), now)
        else:
            value = self._number(key, TemperatureConverter, UnitOfTemperature.CELSIUS)
            if key == CONF_ROOM:
                self.calc.room = value
            else:
                part = "fridge" if key == CONF_FRIDGE_TEMP else "freezer"
                self.calc.set_temperature(part, value)

    # Immediate alerts ------------------------------------------------------
    @callback
    def _check_alerts(self, now: datetime) -> None:
        """Check for an open door and for compartments that are too warm."""
        options = self.options
        temps = self.calc.temps
        texts = self._texts()
        for alert, kind, active, minutes in (
            (
                "door",
                ALERT_DOOR,
                self.calc.door_state,
                options[CONF_DOOR_MINUTES],
            ),
            (
                "fridge_warm",
                ALERT_WARM,
                _above(temps["fridge"], options[CONF_FRIDGE_LIMIT]),
                options[CONF_WARM_MINUTES],
            ),
            (
                "freezer_warm",
                ALERT_WARM,
                _above(temps["freezer"], options[CONF_FREEZER_LIMIT]),
                options[CONF_WARM_MINUTES],
            ),
        ):
            if active is None:
                # Unknown: keep a running alert until there is a good value again
                continue
            if not active:
                self._alert_since.pop(alert, None)
                if alert in self.alerts:
                    self.alerts.discard(alert)
                    if kind in options[CONF_ALERTS]:
                        self._notify(alert, None, "clear_notification", "", "")
                continue
            since = self._alert_since.setdefault(alert, now)
            if alert in self.alerts or elapsed(since, now) < minutes * 60:
                continue
            self.alerts.add(alert)
            if kind not in options[CONF_ALERTS]:
                continue
            if alert == "door":
                message = texts["door_text"].format(minutes=round(minutes))
                icon = "mdi:door-open"
            else:
                part = alert.removesuffix("_warm")
                limit = options[
                    CONF_FRIDGE_LIMIT if part == "fridge" else CONF_FREEZER_LIMIT
                ]
                message = texts["warm_text"].format(
                    minutes=round(minutes),
                    limit=round(limit),
                    value=round(temps[part] or 0, 1),
                )
                if part == "freezer":
                    message += texts["warm_defrost"]
                icon = "mdi:thermometer-alert"
            self._notify(alert, texts[alert], message, "#D32F2F", icon, urgent=True)

    @callback
    def _check_sensors(self, entities: dict[str, list[str]], now: datetime) -> None:
        """Tell which sensors have not been reachable for a while."""
        limit = self.options[CONF_SENSOR_MINUTES] * 60
        unreachable = []
        for entity_id, keys in entities.items():
            state = self.hass.states.get(entity_id)
            silent = (
                state
                and TEMPERATURES.intersection(keys)
                and elapsed(state.last_reported, now) > SILENT_AFTER_HOURS * 3600
            )
            if (
                state
                and not silent
                and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)
            ):
                self._unreachable_since.pop(entity_id, None)
            elif entity_id in self.unreachable or (
                elapsed(self._unreachable_since.setdefault(entity_id, now), now)
                >= limit
            ):
                unreachable.append(entity_id)
        if unreachable == self.unreachable:
            return
        self.unreachable = unreachable
        if ALERT_SENSOR not in self.options[CONF_ALERTS]:
            return
        if not unreachable:
            self._notify("sensor", None, "clear_notification", "", "")
            return
        texts = self._texts()
        missing = {key for entity_id in unreachable for key in entities[entity_id]}
        effects = [
            texts[effect]
            for effect, sources in SENSOR_EFFECTS.items()
            if missing.intersection(sources)
        ]
        names = ", ".join(self._name(entity_id) for entity_id in unreachable)
        self._notify(
            "sensor",
            texts["sensor"],
            f"{names}. {' '.join(effects)}",
            "#F9A825",
            "mdi:access-point-off",
        )

    def _name(self, entity_id: str) -> str:
        state = self.hass.states.get(entity_id)
        return state.name if state else entity_id

    def _texts(self) -> dict[str, str]:
        return MESSAGES.get(self.hass.config.language[:2], MESSAGES["en"])

    # Assessment ------------------------------------------------------------
    @callback
    def _assess(self) -> None:
        self.result = result = self.calc.assess()
        self.trend = self.calc.trend()
        texts = self._texts()
        for event in self.calc.new_events:
            if ALERT_INFO in self.options[CONF_ALERTS] and event["type"] in (
                EVENT_COLDER,
                EVENT_WARMER,
                EVENT_IMPROVED,
            ):
                message = texts[event["type"]].format(
                    change=round(abs(event["change"]))
                )
                self._notify("info", texts["info"], message, "#1E88E5", "mdi:fridge")
            if event["type"] in (EVENT_DEFROSTED, EVENT_COLDER, EVENT_WARMER):
                # What follows is a new situation
                self._notified = GOOD
        self.calc.new_events.clear()

        condition = result.condition
        if condition in (NOTICE, WARNING):
            # Notify when it starts and when a notice becomes a warning.
            # A preliminary notice is only shown in Home Assistant.
            early_notice = result.preliminary and condition == NOTICE
            if (
                ALERT_CONDITION in self.options[CONF_ALERTS]
                and not early_notice
                and SEVERITY[condition] > SEVERITY[self._notified]
            ):
                if result.cause == EVENT_POOR_COOLING:
                    message = texts[result.cause]
                else:
                    message = texts["text"].format(
                        extra=round(result.extra_consumption or 0),
                        cause=texts[result.cause],
                    )
                    if result.preliminary:
                        message += texts["preliminary"]
                self._notify(
                    "condition",
                    texts[condition],
                    message,
                    "#D32F2F" if condition == WARNING else "#F9A825",
                    "mdi:fridge-alert",
                )
            if not early_notice and SEVERITY[condition] > SEVERITY[self._notified]:
                self._notified = condition
        elif (
            condition in (GOOD, BETTER_THAN_REFERENCE)
            and self._notified != GOOD
            and (result.extra_consumption or 0)
            <= self.options[CONF_NOTICE] - NOTICE_HYSTERESIS
        ):
            self._notified = GOOD
            if ALERT_CONDITION in self.options[CONF_ALERTS]:
                self._notify("condition", None, "clear_notification", "", "")
        self.async_save()

    @callback
    def _notify(
        self,
        tag: str,
        title: str | None,
        message: str,
        color: str,
        icon: str,
        *,
        urgent: bool = False,
    ) -> None:
        """Send a message to all chosen phones, or clear it if there is no title."""
        data: dict[str, Any] = {"tag": f"{DOMAIN}_{self.entry.entry_id}_{tag}"}
        payload: dict[str, Any] = {"message": message, "data": data}
        if title is not None:
            payload["title"] = f"{self.entry.title}: {title}"
            data.update(color=color, notification_icon=icon)
        if urgent:
            # Show it immediately, even if the phone is idle
            data.update(ttl=0, priority="high")
        for service in self.options[CONF_NOTIFY]:
            if not self.hass.services.has_service("notify", service):
                _LOGGER.warning("Notify action notify.%s does not exist", service)
                continue
            self.hass.async_create_task(self._async_send(service, payload))

    async def _async_send(self, service: str, payload: dict[str, Any]) -> None:
        try:
            await self.hass.services.async_call(
                "notify", service, payload, blocking=True
            )
        except HomeAssistantError as err:
            _LOGGER.warning("Message to notify.%s failed: %s", service, err)

    # Controls --------------------------------------------------------------
    @callback
    def async_new_reference(self) -> None:
        """Start learning a new reference."""
        now = dt_util.now()
        self.calc.advance(now)
        self.calc.new_reference(now)
        self.calc.new_events.clear()
        self._notified = GOOD
        self._changed()

    @callback
    def _changed(self) -> None:
        self.result = self.calc.assess()
        self.trend = self.calc.trend()
        self.async_save()
        self._update_entities()

    # Entities --------------------------------------------------------------
    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Register an entity for updates."""
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    @callback
    def _update_entities(self) -> None:
        for listener in list(self._listeners):
            listener()
