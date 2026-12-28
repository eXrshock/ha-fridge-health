"""Setup and options."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_NAME, PERCENTAGE
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.translation import async_get_translations
import probatio

from .const import (
    ALERTS,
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
from .monitor import FridgeConfigEntry


def _sensor(device_class: SensorDeviceClass) -> selector.EntitySelector:
    return selector.EntitySelector(
        selector.EntitySelectorConfig(domain="sensor", device_class=device_class)
    )


_DOOR = selector.EntitySelector(
    selector.EntitySelectorConfig(
        domain="binary_sensor",
        device_class=[
            BinarySensorDeviceClass.DOOR,
            BinarySensorDeviceClass.OPENING,
            BinarySensorDeviceClass.WINDOW,
        ],
    )
)

SOURCES = {
    probatio.Required(CONF_POWER): _sensor(SensorDeviceClass.POWER),
    probatio.Required(CONF_ENERGY): _sensor(SensorDeviceClass.ENERGY),
    probatio.Required(CONF_ROOM): _sensor(SensorDeviceClass.TEMPERATURE),
    probatio.Optional(CONF_FRIDGE_TEMP): _sensor(SensorDeviceClass.TEMPERATURE),
    probatio.Optional(CONF_FREEZER_TEMP): _sensor(SensorDeviceClass.TEMPERATURE),
    probatio.Optional(CONF_FRIDGE_DOOR): _DOOR,
    probatio.Optional(CONF_FREEZER_DOOR): _DOOR,
    probatio.Optional(CONF_SHARED_DOOR): _DOOR,
}


def _number(minimum: float, maximum: float, unit: str) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=1,
            unit_of_measurement=unit,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def _door_errors(data: dict[str, Any]) -> dict[str, str]:
    """Check that no opening would be counted twice."""
    single = [data[key] for key in (CONF_FRIDGE_DOOR, CONF_FREEZER_DOOR) if key in data]
    if (CONF_SHARED_DOOR in data and single) or len(set(single)) < len(single):
        return {CONF_SHARED_DOOR: "door_twice"}
    return {}


class FridgeHealthConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up an appliance."""

    VERSION = 1
    MINOR_VERSION = 2

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the name and the sensors."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self._async_abort_entries_match({CONF_POWER: user_input[CONF_POWER]})
            if not (errors := _door_errors(user_input)):
                return self.async_create_entry(
                    title=user_input.pop(CONF_NAME), data=user_input
                )
        name = "Kühlschrank" if self.hass.config.language[:2] == "de" else "Fridge"
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                probatio.Schema(
                    {
                        probatio.Required(
                            CONF_NAME, default=name
                        ): selector.TextSelector(),
                        **SOURCES,
                    }
                ),
                user_input,
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the sensors without losing the reference."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            self._async_abort_entries_match({CONF_POWER: user_input[CONF_POWER]})
            if not (errors := _door_errors(user_input)):
                return self.async_update_reload_and_abort(entry, data=user_input)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                probatio.Schema(SOURCES), user_input or entry.data
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: FridgeConfigEntry,
    ) -> FridgeHealthOptionsFlow:
        """Return the options flow."""
        return FridgeHealthOptionsFlow()


class FridgeHealthOptionsFlow(OptionsFlowWithReload):
    """Change limits and notifications."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the options."""
        errors: dict[str, str] = {}
        current = {**DEFAULTS, **self.config_entry.options}
        if user_input is not None:
            if user_input[CONF_WARNING] > user_input[CONF_NOTICE]:
                return self.async_create_entry(data=user_input)
            errors[CONF_WARNING] = "warning_too_low"
            current = user_input

        phones = {
            service
            for service in self.hass.services.async_services_for_domain("notify")
            if service.startswith("mobile_app_")
        }
        phones.update(current.get(CONF_NOTIFY, []))
        # The frontend caches translations, so a label that is new after an update would
        # be missing until it is reloaded. The labels sent here are used in that case.
        labels = await async_get_translations(
            self.hass, self.hass.config.language, "selector", [DOMAIN]
        )
        schema = probatio.Schema(
            {
                probatio.Optional(CONF_NOTIFY, default=[]): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=sorted(phones),
                        multiple=True,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                probatio.Optional(CONF_ALERTS, default=[]): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            selector.SelectOptionDict(
                                value=alert,
                                label=labels.get(
                                    f"component.{DOMAIN}.selector.alerts"
                                    f".options.{alert}",
                                    alert,
                                ),
                            )
                            for alert in ALERTS
                        ],
                        multiple=True,
                        mode=selector.SelectSelectorMode.LIST,
                        translation_key="alerts",
                    )
                ),
                probatio.Required(CONF_DOOR_MINUTES): _number(1, 60, "min"),
                probatio.Required(CONF_FRIDGE_LIMIT): _number(4, 20, "°C"),
                probatio.Required(CONF_FREEZER_LIMIT): _number(-25, 0, "°C"),
                probatio.Required(CONF_WARM_MINUTES): _number(5, 240, "min"),
                probatio.Required(CONF_SENSOR_MINUTES): _number(5, 1440, "min"),
                probatio.Required(CONF_NOTICE): _number(5, 100, PERCENTAGE),
                probatio.Required(CONF_WARNING): _number(10, 200, PERCENTAGE),
                probatio.Required(CONF_THRESHOLD): _number(5, 500, "W"),
                probatio.Required(CONF_CORRECTION): _number(0, 20, "%/K"),
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(schema, current),
            errors=errors,
        )
