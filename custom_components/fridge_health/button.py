"""Button."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import FridgeEntity
from .monitor import FridgeConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FridgeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the button."""
    async_add_entities([NewReferenceButton(entry.runtime_data, "new_reference")])


class NewReferenceButton(FridgeEntity, ButtonEntity):
    """Starts learning a new reference."""

    # Keeps it away from generated dashboards and voice assistants
    _attr_entity_category = EntityCategory.CONFIG

    async def async_press(self) -> None:
        """Handle the press."""
        self.monitor.async_new_reference()
