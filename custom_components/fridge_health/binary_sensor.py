"""Binary sensors."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONF_FREEZER_DOOR,
    CONF_FREEZER_TEMP,
    CONF_FRIDGE_DOOR,
    CONF_FRIDGE_TEMP,
    CONF_SHARED_DOOR,
)
from .entity import FridgeEntity
from .logic import BETTER_THAN_REFERENCE, GOOD, NOTICE, WARNING
from .monitor import FridgeConfigEntry, FridgeMonitor

PARALLEL_UPDATES = 0

ALERT_SENSORS = (
    (
        "door",
        "door_open_too_long",
        (CONF_FRIDGE_DOOR, CONF_FREEZER_DOOR, CONF_SHARED_DOOR),
    ),
    ("fridge_warm", "fridge_too_warm", (CONF_FRIDGE_TEMP,)),
    ("freezer_warm", "freezer_too_warm", (CONF_FREEZER_TEMP,)),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FridgeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    monitor = entry.runtime_data
    entities: list[BinarySensorEntity] = [
        CompressorSensor(monitor),
        ProblemSensor(monitor),
        PreliminarySensor(monitor),
        UnreachableSensor(monitor),
    ]
    entities.extend(
        AlertSensor(monitor, alert, key)
        for alert, key, sources in ALERT_SENSORS
        if any(entry.data.get(source) for source in sources)
    )
    async_add_entities(entities)


class AlertSensor(FridgeEntity, BinarySensorEntity):
    """On while a door is open for too long or a compartment is too warm."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, monitor: FridgeMonitor, alert: str, key: str) -> None:
        """Initialize the sensor."""
        super().__init__(monitor, key)
        self._alert = alert

    @property
    def is_on(self) -> bool:
        """Return if the alert is active."""
        return self._alert in self.monitor.alerts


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


class UnreachableSensor(FridgeEntity, BinarySensorEntity):
    """On while a source sensor has not been reachable for a while."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, monitor: FridgeMonitor) -> None:
        """Initialize the sensor."""
        super().__init__(monitor, "sensor_unreachable")

    @property
    def is_on(self) -> bool:
        """Return if a sensor is not reachable."""
        return bool(self.monitor.unreachable)

    @property
    def extra_state_attributes(self) -> dict[str, list[str]]:
        """Return which sensors are affected."""
        return {"sensors": self.monitor.unreachable}


class PreliminarySensor(FridgeEntity, BinarySensorEntity):
    """On while the assessment is based on only a few days."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, monitor: FridgeMonitor) -> None:
        """Initialize the sensor."""
        super().__init__(monitor, "preliminary")

    @property
    def is_on(self) -> bool:
        """Return if the assessment is preliminary."""
        return self.monitor.result.preliminary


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
