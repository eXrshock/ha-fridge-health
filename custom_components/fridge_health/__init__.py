"""Fridge Health: detects slow degradation of fridges and freezers."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import ALERT_SENSOR, CONF_ALERTS, DOMAIN, PLATFORMS
from .monitor import FridgeConfigEntry, FridgeMonitor, get_store

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

CARD = "fridge-health-card.js"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Provide the dashboard card."""
    url = f"/{DOMAIN}/{CARD}"
    path = Path(__file__).parent / "frontend" / CARD
    await hass.http.async_register_static_paths([StaticPathConfig(url, str(path))])
    # The version makes browsers load the new card after an update
    integration = await async_get_integration(hass, DOMAIN)
    add_extra_js_url(hass, f"{url}?v={integration.version}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: FridgeConfigEntry) -> bool:
    """Set up an appliance."""
    monitor = FridgeMonitor(hass, entry)
    await monitor.async_start()
    entry.runtime_data = monitor
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: FridgeConfigEntry) -> bool:
    """Turn on messages that are new since the options were saved."""
    if entry.version > 1:
        return False
    if entry.minor_version < 2:
        options = dict(entry.options)
        if CONF_ALERTS in options:
            options[CONF_ALERTS] = [*options[CONF_ALERTS], ALERT_SENSOR]
        hass.config_entries.async_update_entry(entry, options=options, minor_version=2)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: FridgeConfigEntry) -> bool:
    """Unload an appliance."""
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.async_stop()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: FridgeConfigEntry) -> None:
    """Delete the saved data."""
    await get_store(hass, entry.entry_id).async_remove()
