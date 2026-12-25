"""The Monoprice 6-Zone Amplifier integration."""
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.typing import ConfigType

from .const import CONF_NOT_FIRST_RUN, DOMAIN
from .coordinator import MonopriceConfigEntry, MonopriceCoordinator, snapshot_store
from .services import async_setup_services

PLATFORMS = [Platform.MEDIA_PLAYER, Platform.NUMBER, Platform.SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the component."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: MonopriceConfigEntry) -> bool:
    """Set up Monoprice 6-Zone Amplifier from a config entry."""
    coordinator = MonopriceCoordinator(hass, entry, _units_in_use(hass, entry))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    if not entry.data.get(CONF_NOT_FIRST_RUN):
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_NOT_FIRST_RUN: True}
        )

    _migrate_device_identifiers(hass, entry)
    _remove_switches(hass, entry)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


@callback
def _units_in_use(hass: HomeAssistant, entry: MonopriceConfigEntry) -> set[int]:
    """Return the amplifier units with enabled entities, empty on the first run."""
    prefix = f"{entry.entry_id}_"
    return {
        int(entity.unique_id.removeprefix(prefix)[0])
        for entity in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
        if not entity.disabled
    }


@callback
def _migrate_device_identifiers(
    hass: HomeAssistant, entry: MonopriceConfigEntry
) -> None:
    """Move devices from the integer zone identifiers used up to release 1.2.3.

    Updating them in place keeps the device ids, names and areas.
    """
    registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
        for domain, zone_id in device.identifiers:
            if domain != DOMAIN or not isinstance(zone_id, int):
                continue
            new_identifier = (DOMAIN, f"{entry.entry_id}_{zone_id}")
            # Both exist if an older release ran again after the migration
            if registry.async_get_device_by_identifier(new_identifier, entry.entry_id):
                continue
            registry.async_update_device(device.id, new_identifiers={new_identifier})


@callback
def _remove_switches(hass: HomeAssistant, entry: MonopriceConfigEntry) -> None:
    """Remove the do not disturb switches, which only release 1.3.1 had."""
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.domain == Platform.SWITCH:
            registry.async_remove(entity.entity_id)


async def async_unload_entry(hass: HomeAssistant, entry: MonopriceConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await hass.async_add_executor_job(entry.runtime_data.close)

    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: MonopriceConfigEntry) -> None:
    """Remove the stored snapshots with the config entry."""
    await snapshot_store(hass, entry.entry_id).async_remove()
