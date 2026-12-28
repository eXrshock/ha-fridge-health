"""Connects the source entities with the calculation."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import logging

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
    CONF_BOOST_HOURS,
    CONF_CORRECTION,
    CONF_ENERGY,
    CONF_FREEZER_DOOR,
    CONF_FREEZER_TEMP,
    CONF_FRIDGE_DOOR,
    CONF_FRIDGE_TEMP,
    CONF_LEVEL,
    CONF_NOTICE,
    CONF_NOTIFY,
    CONF_POWER,
    CONF_ROOM,
    CONF_THRESHOLD,
    CONF_WARNING,
    DEFAULTS,
    DOMAIN,
)
from .logic import GOOD, NOTICE, WARNING, Assessment, Calculator

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
SAVE_EVERY_MINUTES = 5

SOURCES = (
    CONF_POWER,
    CONF_ENERGY,
    CONF_ROOM,
    CONF_FRIDGE_TEMP,
    CONF_FREEZER_TEMP,
    CONF_FRIDGE_DOOR,
    CONF_FREEZER_DOOR,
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
    },
    "de": {
        NOTICE: "Hinweis",
        WARNING: "Warnung",
        "text": "Braucht {extra} % mehr Strom als in der Referenz. Verdacht: {cause}",
        "door_opened_more": "Tür wird öfter geöffnet",
        "fridge_seal": "Dichtung am Kühlfach prüfen",
        "freezer_seal": "Dichtung am Eisfach prüfen",
        "ice_or_condenser": "Eis im Eisfach oder Kühlkörper verschmutzt",
    },
}

type FridgeConfigEntry = ConfigEntry[FridgeMonitor]


def get_store(hass: HomeAssistant, entry_id: str) -> Store:
    """Return the storage of a config entry."""
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}")


class FridgeMonitor:
    """Watches one appliance."""

    def __init__(self, hass: HomeAssistant, entry: FridgeConfigEntry) -> None:
        """Initialize the monitor."""
        self.hass = hass
        self.entry = entry
        self.options = {**DEFAULTS, **entry.options}
        self.calc = Calculator(
            entry.data[CONF_LEVEL],
            notice=self.options[CONF_NOTICE],
            warning=self.options[CONF_WARNING],
            correction=self.options[CONF_CORRECTION],
        )
        self.result = Assessment()
        self._notified = GOOD
        self._store = get_store(hass, entry.entry_id)
        self._listeners: set[Callable[[], None]] = set()

    async def async_start(self) -> None:
        """Load saved data and start listening."""
        if data := await self._store.async_load():
            self.calc.load(data["calculator"])
            self._notified = data["notified"]
        now = dt_util.now()
        # Close a day that ended while Home Assistant was off
        self.calc.advance(now)
        entities = {}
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
        self.calc.advance(dt_util.now())
        await self._store.async_save(self._data())

    def _data(self) -> dict:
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
            return converter.convert(
                float(state.state),
                state.attributes.get(ATTR_UNIT_OF_MEASUREMENT, unit),
                unit,
            )
        except (ValueError, TypeError):
            return None

    def _door(self, key: str) -> bool | None:
        state = self.hass.states.get(self.entry.data[key])
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        return state.state == STATE_ON

    def _read(self, key: str, now: datetime) -> None:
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
        else:
            value = self._number(key, TemperatureConverter, UnitOfTemperature.CELSIUS)
            if key == CONF_ROOM:
                self.calc.room = value
            elif key == CONF_FRIDGE_TEMP:
                self.calc.temps["fridge"] = value
            else:
                self.calc.temps["freezer"] = value

    # Assessment ------------------------------------------------------------
    @callback
    def _assess(self) -> None:
        self.result = self.calc.assess()
        condition = self.result.condition
        if condition in (NOTICE, WARNING):
            # Notify when it starts and when a notice becomes a warning
            if condition != self._notified and self._notified != WARNING:
                self.hass.async_create_task(self._async_notify(self.result))
            self._notified = condition
        elif condition == GOOD:
            self._notified = GOOD
        self.async_save()

    async def _async_notify(self, result: Assessment) -> None:
        texts = MESSAGES.get(self.hass.config.language[:2], MESSAGES["en"])
        for service in self.options[CONF_NOTIFY]:
            if not self.hass.services.has_service("notify", service):
                _LOGGER.warning("Notify action notify.%s does not exist", service)
                continue
            await self.hass.services.async_call(
                "notify",
                service,
                {
                    "title": f"{self.entry.title}: {texts[result.condition]}",
                    "message": texts["text"].format(
                        extra=round(result.extra_consumption or 0),
                        cause=texts[result.cause],
                    ),
                    "data": {
                        "tag": f"{DOMAIN}_{self.entry.entry_id}",
                        "color": "#D32F2F"
                        if result.condition == WARNING
                        else "#F9A825",
                        "notification_icon": "mdi:fridge-alert",
                    },
                },
            )

    # Controls --------------------------------------------------------------
    @callback
    def async_set_level(self, level: str) -> None:
        """Change the thermostat level."""
        self.calc.advance(dt_util.now())
        self.calc.set_level(level)
        self._changed()

    @callback
    def async_set_boost(self, active: bool) -> None:
        """Start or stop fast cooling."""
        now = dt_util.now()
        self.calc.advance(now)
        hours = self.options[CONF_BOOST_HOURS]
        self.calc.set_boost(
            dt_util.utcnow() + timedelta(hours=hours) if active else None
        )
        self._changed()

    @callback
    def async_new_reference(self) -> None:
        """Start learning a new reference."""
        now = dt_util.now()
        self.calc.advance(now)
        self.calc.new_reference(now)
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
