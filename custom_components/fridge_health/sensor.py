"""Sensors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfEnergy,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONF_ENERGY,
    CONF_FREEZER_DOOR,
    CONF_FREEZER_LIMIT,
    CONF_FREEZER_TEMP,
    CONF_FRIDGE_DOOR,
    CONF_FRIDGE_LIMIT,
    CONF_FRIDGE_TEMP,
    CONF_NOTICE,
    CONF_POWER,
    CONF_SHARED_DOOR,
    CONF_WARNING,
)
from .entity import FridgeEntity
from .logic import (
    CAUSES,
    CONDITIONS,
    EARLY_COMPARE_DAYS,
    EARLY_REFERENCE_DAYS,
    LEARNING,
)
from .monitor import FridgeConfigEntry, FridgeMonitor

PARALLEL_UPDATES = 0

# Days until the first assessment
EARLY_DAYS = EARLY_REFERENCE_DAYS + EARLY_COMPARE_DAYS
# Entities that the dashboard card shows directly
CARD_SOURCES = (
    CONF_POWER,
    CONF_ENERGY,
    CONF_FRIDGE_TEMP,
    CONF_FREEZER_TEMP,
    CONF_FRIDGE_DOOR,
    CONF_FREEZER_DOOR,
    CONF_SHARED_DOOR,
)


@dataclass(frozen=True, kw_only=True)
class FridgeSensorDescription(SensorEntityDescription):
    """Description of a sensor."""

    value: Callable[[FridgeMonitor], Any]
    attributes: Callable[[FridgeMonitor], dict[str, Any]] | None = None
    requires: tuple[str, ...] = ()


def _day(monitor: FridgeMonitor, field: str) -> float | None:
    return getattr(monitor.calc.day, field) if monitor.calc.day else None


def _details(monitor: FridgeMonitor) -> dict[str, Any]:
    result = monitor.result
    learning = result.condition == LEARNING and result.days < EARLY_DAYS
    return {
        "learning_day": result.days if learning else None,
        "learning_total": EARLY_DAYS if learning else None,
        "notice_limit": monitor.options[CONF_NOTICE],
        "warning_limit": monitor.options[CONF_WARNING],
        "fridge_limit": monitor.options[CONF_FRIDGE_LIMIT],
        "freezer_limit": monitor.options[CONF_FREEZER_LIMIT],
        "sources": {
            key: monitor.entry.data[key]
            for key in CARD_SOURCES
            if monitor.entry.data.get(key)
        },
        "preliminary": result.preliminary,
        "learning_since": monitor.calc.start,
        "operating_point": monitor.calc.point,
        "last_defrost": monitor.calc.last_defrost,
        "room_influence": round(monitor.calc.room_correction, 1),
        "last_event": monitor.calc.events[-1] if monitor.calc.events else None,
        "reference": _rounded(result.reference),
        "current": _rounded(result.current),
        "change_percent": result.change or None,
    }


def _rounded(values: dict[str, float | None] | None) -> dict[str, Any] | None:
    if values is None:
        return None
    return {k: None if v is None else round(v, 3) for k, v in values.items()}


def _reference_kwh(monitor: FridgeMonitor) -> float | None:
    reference = monitor.result.reference
    return reference["kwh"] if reference else None


SENSORS = (
    FridgeSensorDescription(
        key="condition",
        device_class=SensorDeviceClass.ENUM,
        options=CONDITIONS,
        value=lambda m: m.result.condition,
        attributes=_details,
    ),
    FridgeSensorDescription(
        key="cause",
        device_class=SensorDeviceClass.ENUM,
        options=CAUSES,
        value=lambda m: m.result.cause,
    ),
    FridgeSensorDescription(
        key="extra_consumption",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value=lambda m: m.result.extra_consumption,
    ),
    FridgeSensorDescription(
        key="learning_progress",
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda m: m.result.progress,
    ),
    FridgeSensorDescription(
        key="reference_consumption",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=_reference_kwh,
    ),
    FridgeSensorDescription(
        key="energy_today",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=2,
        value=lambda m: _day(m, "kwh"),
    ),
    FridgeSensorDescription(
        key="runtime_today",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        suggested_unit_of_measurement=UnitOfTime.HOURS,
        suggested_display_precision=1,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value=lambda m: round(_day(m, "running_s") or 0),
    ),
    FridgeSensorDescription(
        key="starts_today",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value=lambda m: _day(m, "starts"),
    ),
    FridgeSensorDescription(
        key="fridge_openings_today",
        state_class=SensorStateClass.TOTAL_INCREASING,
        requires=(CONF_FRIDGE_DOOR,),
        value=lambda m: _day(m, "fridge_openings"),
    ),
    FridgeSensorDescription(
        key="freezer_openings_today",
        state_class=SensorStateClass.TOTAL_INCREASING,
        requires=(CONF_FREEZER_DOOR,),
        value=lambda m: _day(m, "freezer_openings"),
    ),
    FridgeSensorDescription(
        key="openings_today",
        state_class=SensorStateClass.TOTAL_INCREASING,
        requires=(CONF_SHARED_DOOR,),
        value=lambda m: _day(m, "shared_openings"),
    ),
    FridgeSensorDescription(
        key="open_today",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        suggested_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_display_precision=0,
        state_class=SensorStateClass.TOTAL_INCREASING,
        requires=(CONF_FRIDGE_DOOR, CONF_FREEZER_DOOR, CONF_SHARED_DOOR),
        value=lambda m: round(_day(m, "open_s") or 0),
    ),
    FridgeSensorDescription(
        key="fridge_warming",
        native_unit_of_measurement="K/h",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        requires=(CONF_FRIDGE_TEMP,),
        value=lambda m: m.calc.rates["fridge"],
    ),
    FridgeSensorDescription(
        key="freezer_warming",
        native_unit_of_measurement="K/h",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        requires=(CONF_FREEZER_TEMP,),
        value=lambda m: m.calc.rates["freezer"],
    ),
    FridgeSensorDescription(
        key="fridge_cooling",
        native_unit_of_measurement="K/h",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        entity_registry_enabled_default=False,
        requires=(CONF_FRIDGE_TEMP,),
        value=lambda m: m.calc.rates["fridge_cool"],
    ),
    FridgeSensorDescription(
        key="freezer_cooling",
        native_unit_of_measurement="K/h",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        entity_registry_enabled_default=False,
        requires=(CONF_FREEZER_TEMP,),
        value=lambda m: m.calc.rates["freezer_cool"],
    ),
    FridgeSensorDescription(
        key="trend",
        native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=0,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda m: m.trend["change"] if m.trend else None,
        attributes=lambda m: {"since": m.trend["since"] if m.trend else None},
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FridgeConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    async_add_entities(
        FridgeSensor(entry.runtime_data, description)
        for description in SENSORS
        if not description.requires
        or any(entry.data.get(source) for source in description.requires)
    )


class FridgeSensor(FridgeEntity, SensorEntity):
    """Calculated value of an appliance."""

    _unrecorded_attributes = frozenset(
        {
            "learning_total",
            "notice_limit",
            "warning_limit",
            "fridge_limit",
            "freezer_limit",
            "sources",
        }
    )
    entity_description: FridgeSensorDescription

    def __init__(
        self, monitor: FridgeMonitor, description: FridgeSensorDescription
    ) -> None:
        """Initialize the sensor."""
        super().__init__(monitor, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        """Return the value."""
        return self.entity_description.value(self.monitor)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the details of the assessment."""
        if self.entity_description.attributes is None:
            return None
        return self.entity_description.attributes(self.monitor)
