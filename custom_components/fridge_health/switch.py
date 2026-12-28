"""Switch."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .entity import FridgeEntity
from .monitor import FridgeConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FridgeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the switch."""
    async_add_entities([BoostSwitch(entry.runtime_data, "boost")])


class BoostSwitch(FridgeEntity, SwitchEntity):
    """Tells the integration that fast cooling is active.

    It does not control the appliance and turns itself off.
    """

    @property
    def is_on(self) -> bool:
        """Return if fast cooling is active."""
        return self.monitor.calc.boost_active(dt_util.now())

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Start fast cooling."""
        self.monitor.async_set_boost(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Stop fast cooling."""
        self.monitor.async_set_boost(False)
