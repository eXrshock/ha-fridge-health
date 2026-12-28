"""Binary sensors."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import FridgeEntity
from .logic import BETTER_THAN_REFERENCE, GOOD, NOTICE, WARNING
from .monitor import FridgeConfigEntry, FridgeMonitor

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FridgeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    async_add_entities(
        [CompressorSensor(entry.runtime_data), ProblemSensor(entry.runtime_data)]
    )


class CompressorSensor(FridgeEntity, BinarySensorEntity):
    """On while the compressor is running."""

    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, monitor: FridgeMonitor) -> None:
        """Initialize the sensor."""
        super().__init__(monitor, "compressor")

    @property
    def available(self) -> bool:
        """Return if the power sensor has a value."""
        return self.monitor.calc.compressor is not None

    @property
    def is_on(self) -> bool | None:
        """Return if the compressor is running."""
        return self.monitor.calc.compressor


class ProblemSensor(FridgeEntity, BinarySensorEntity):
    """On if the condition is a notice or a warning."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, monitor: FridgeMonitor) -> None:
        """Initialize the sensor."""
        super().__init__(monitor, "problem")

    @property
    def is_on(self) -> bool | None:
        """Return if there is a problem, or None if it cannot be assessed."""
        condition = self.monitor.result.condition
        if condition in (NOTICE, WARNING):
            return True
        return False if condition in (GOOD, BETTER_THAN_REFERENCE) else None
