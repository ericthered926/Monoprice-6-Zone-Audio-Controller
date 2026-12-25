"""Diagnostics for the Monoprice 6-Zone Amplifier integration."""
from dataclasses import asdict
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .coordinator import MonopriceConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: MonopriceConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    config = {"data": dict(entry.data), "options": dict(entry.options)}
    # Disabled, or the amplifier didn't answer during the setup
    if entry.state is not ConfigEntryState.LOADED:
        return {**config, "connected": False, "last_error": entry.reason}

    coordinator = entry.runtime_data
    error = coordinator.last_exception
    return {
        **config,
        "connected": coordinator.last_update_success,
        "last_error": str(error) if error else None,
        "units": list(coordinator.units),
        "units_read_zone_by_zone": sorted(coordinator.single_zone_units),
        "zones": {
            zone: asdict(status) for zone, status in sorted(coordinator.data.items())
        },
    }
