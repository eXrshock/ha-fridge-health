"""Setup and options."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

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
    DEFAULT_LEVEL,
    DEFAULTS,
    DOMAIN,
    LEVELS,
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
    vol.Required(CONF_POWER): _sensor(SensorDeviceClass.POWER),
    vol.Required(CONF_ENERGY): _sensor(SensorDeviceClass.ENERGY),
    vol.Required(CONF_ROOM): _sensor(SensorDeviceClass.TEMPERATURE),
    vol.Optional(CONF_FRIDGE_TEMP): _sensor(SensorDeviceClass.TEMPERATURE),
    vol.Optional(CONF_FREEZER_TEMP): _sensor(SensorDeviceClass.TEMPERATURE),
    vol.Optional(CONF_FRIDGE_DOOR): _DOOR,
    vol.Optional(CONF_FREEZER_DOOR): _DOOR,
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


class FridgeHealthConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up an appliance."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the name, the sensors and the thermostat level."""
        if user_input is not None:
            self._async_abort_entries_match({CONF_POWER: user_input[CONF_POWER]})
            return self.async_create_entry(
                title=user_input.pop(CONF_NAME), data=user_input
            )
        name = "Kühlschrank" if self.hass.config.language[:2] == "de" else "Fridge"
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME, default=name): selector.TextSelector(),
                    **SOURCES,
                    vol.Required(
                        CONF_LEVEL, default=DEFAULT_LEVEL
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=LEVELS, mode=selector.SelectSelectorMode.DROPDOWN
                        )
                    ),
                }
            ),
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the sensors without losing the reference."""
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            return self.async_update_reload_and_abort(
                entry, data={CONF_LEVEL: entry.data[CONF_LEVEL], **user_input}
            )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(SOURCES), entry.data
            ),
        )

    @staticmethod
    @callback
    def async_get_options_flow(entry: FridgeConfigEntry) -> FridgeHealthOptionsFlow:
        """Return the options flow."""
        return FridgeHealthOptionsFlow()


class FridgeHealthOptionsFlow(OptionsFlowWithReload):
    """Change limits and notifications."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the options."""
        errors = {}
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
        schema = vol.Schema(
            {
                vol.Optional(CONF_NOTIFY, default=[]): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=sorted(phones),
                        multiple=True,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Required(CONF_NOTICE): _number(5, 100, PERCENTAGE),
                vol.Required(CONF_WARNING): _number(10, 200, PERCENTAGE),
                vol.Required(CONF_THRESHOLD): _number(5, 500, "W"),
                vol.Required(CONF_BOOST_HOURS): _number(1, 72, "h"),
                vol.Required(CONF_CORRECTION): _number(0, 20, "%/K"),
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(schema, current),
            errors=errors,
        )
