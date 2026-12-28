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
    CONF_CORRECTION,
    CONF_ENERGY,
    CONF_FREEZER_DOOR,
    CONF_FREEZER_TEMP,
    CONF_FRIDGE_DOOR,
    CONF_FRIDGE_TEMP,
    CONF_NOTICE,
    CONF_NOTIFY,
    CONF_POWER,
    CONF_ROOM,
    CONF_SHARED_DOOR,
    CONF_THRESHOLD,
    CONF_WARNING,
    DEFAULTS,
    DOMAIN,
)
from .logic import (
    BETTER_THAN_REFERENCE,
    EVENT_COLDER,
    EVENT_IMPROVED,
    EVENT_POOR_COOLING,
    EVENT_WARMER,
    GOOD,
    NOTICE,
    SHARED,
    WARNING,
    Assessment,
    Calculator,
)

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 2
SAVE_EVERY_MINUTES = 5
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

MESSAGES = {
    "en": {
        NOTICE: "Notice",
        WARNING: "Warning",
        "text": "Uses {extra} % more energy than in the reference. Possible cause: {cause}",
        "door_opened_more": "door is opened more often",
        "fridge_seal": "check the fridge door seal",
        "freezer_seal": "check the freezer door seal",
        "ice_or_condenser": "ice in the freezer or a dirty condenser",
        "info": "Info",
        "poor_cooling": "The compressor runs longer, but it gets warmer inside. "
        "Please check the appliance and the food.",
        EVENT_COLDER: "It is now about {change} °C colder inside. Was the thermostat "
        "turned up? A separate reference is used for this setting.",
        EVENT_WARMER: "It is now about {change} °C warmer inside. Was the thermostat "
        "turned down? If not, please check the appliance.",
        EVENT_IMPROVED: "Uses {change} % less energy than before. This is the new "
        "reference.",
    },
    "de": {
        NOTICE: "Hinweis",
        WARNING: "Warnung",
        "text": "Braucht {extra} % mehr Strom als in der Referenz. Verdacht: {cause}",
        "door_opened_more": "Tür wird öfter geöffnet",
        "fridge_seal": "Dichtung am Kühlfach prüfen",
        "freezer_seal": "Dichtung am Eisfach prüfen",
        "ice_or_condenser": "Eis im Eisfach oder Kühlkörper verschmutzt",
        "info": "Info",
        "poor_cooling": "Der Kompressor läuft länger, trotzdem wird es innen wärmer. "
        "Bitte Gerät und Lebensmittel prüfen.",
        EVENT_COLDER: "Innen ist es jetzt etwa {change} °C kälter. Wurde der Regler "
        "höher gestellt? Für diese Einstellung gilt eine eigene Referenz.",
        EVENT_WARMER: "Innen ist es jetzt etwa {change} °C wärmer. Wurde der Regler "
        "niedriger gestellt? Falls nicht, bitte das Gerät prüfen.",
        EVENT_IMPROVED: "Braucht {change} % weniger Strom als bisher. Das ist ab "
        "jetzt die neue Referenz.",
    },
}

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
        self._notified = GOOD
        self._store = get_store(hass, entry.entry_id)
        self._listeners: set[Callable[[], None]] = set()
        self._unavailable: set[str] = set()
        self._missing: dict[str, int] = {}

    async def async_start(self) -> None:
        """Load saved data and start listening."""
        if data := await self._store.async_load():
            self.calc.load(data["calculator"])
            self._notified = data["notified"]
        now = dt_util.now()
        # Close a day that ended while Home Assistant was off
        self.calc.advance(now)
        entities: dict[str, list[str]] = {}
        for key in SOURCES:
            if entity_id := self.entry.data.get(key):
                entities.setdefault(entity_id, []).append(key)
                self._read(key, now)
        self.result = self.calc.assess()

        @callback
        def _state_changed(event: Event[EventStateChangedData]) -> None:
            moment = dt_util.now()
            closed = self.calc.advance(moment)
            for key in entities[event.data["entity_id"]]:
                self._read(key, moment)
            if closed:
                self._assess()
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
            self._update_entities()

        @callback
        def _final_write(_: Event) -> None:
            self.calc.advance(dt_util.now())
            self.async_save()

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
        return {"calculator": self.calc.dump(), "notified": self._notified}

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

    # Assessment ------------------------------------------------------------
    @callback
    def _assess(self) -> None:
        self.result = result = self.calc.assess()
        texts = MESSAGES.get(self.hass.config.language[:2], MESSAGES["en"])
        for event in self.calc.new_events:
            if event["type"] in (EVENT_COLDER, EVENT_WARMER, EVENT_IMPROVED):
                message = texts[event["type"]].format(
                    change=round(abs(event["change"]))
                )
                self._notify("info", texts["info"], message, "#1E88E5", "mdi:fridge")
        self.calc.new_events.clear()

        condition = result.condition
        if condition in (NOTICE, WARNING):
            # Notify when it starts and when a notice becomes a warning
            if condition != self._notified and self._notified != WARNING:
                if result.cause == EVENT_POOR_COOLING:
                    message = texts[result.cause]
                else:
                    message = texts["text"].format(
                        extra=round(result.extra_consumption or 0),
                        cause=texts[result.cause],
                    )
                self._notify(
                    "condition",
                    texts[condition],
                    message,
                    "#D32F2F" if condition == WARNING else "#F9A825",
                    "mdi:fridge-alert",
                )
            self._notified = condition
        elif condition in (GOOD, BETTER_THAN_REFERENCE):
            self._notified = GOOD
        self.async_save()

    @callback
    def _notify(
        self, tag: str, title: str, message: str, color: str, icon: str
    ) -> None:
        for service in self.options[CONF_NOTIFY]:
            if not self.hass.services.has_service("notify", service):
                _LOGGER.warning("Notify action notify.%s does not exist", service)
                continue
            self.hass.async_create_task(
                self.hass.services.async_call(
                    "notify",
                    service,
                    {
                        "title": f"{self.entry.title}: {title}",
                        "message": message,
                        "data": {
                            "tag": f"{DOMAIN}_{self.entry.entry_id}_{tag}",
                            "color": color,
                            "notification_icon": icon,
                        },
                    },
                )
            )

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
