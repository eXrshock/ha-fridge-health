"""Select."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import LEVELS
from .entity import FridgeEntity
from .monitor import FridgeConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FridgeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the select."""
    async_add_entities([LevelSelect(entry.runtime_data, "level")])


class LevelSelect(FridgeEntity, SelectEntity):
    """Thermostat level that is set on the appliance."""

    _attr_options = LEVELS

    @property
    def current_option(self) -> str:
        """Return the level."""
        return self.monitor.calc.level

    async def async_select_option(self, option: str) -> None:
        """Change the level."""
        self.monitor.async_set_level(option)
