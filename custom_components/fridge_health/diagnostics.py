"""Diagnostics."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.core import HomeAssistant

from .monitor import FridgeConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: FridgeConfigEntry
) -> dict[str, Any]:
    """Return the stored days and the assessment."""
    monitor = entry.runtime_data
    return {
        "data": dict(entry.data),
        "options": monitor.options,
        "assessment": asdict(monitor.result),
        "calculator": monitor.calc.dump(),
    }
