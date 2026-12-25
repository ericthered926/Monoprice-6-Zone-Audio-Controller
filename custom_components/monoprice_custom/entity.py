"""Base entity for the Monoprice 6-Zone Amplifier."""
from pymonoprice import ZoneStatus

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import MonopriceCoordinator


class MonopriceEntity(CoordinatorEntity[MonopriceCoordinator]):
    """An entity of one amplifier zone."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: MonopriceCoordinator, zone_id: int) -> None:
        """Initialize the zone."""
        super().__init__(coordinator)
        self._zone_id = zone_id
        zone_unique_id = f"{coordinator.config_entry.entry_id}_{zone_id}"
        self._attr_unique_id = zone_unique_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, zone_unique_id)},
            manufacturer="Monoprice",
            model="6-Zone Amplifier",
            name=f"Zone {zone_id}",
        )
        # Zones of expansion units are only enabled if the unit was found
        self._attr_entity_registry_enabled_default = (
            zone_id < 20 or zone_id // 10 in coordinator.units
        )

    @property
    def _status(self) -> ZoneStatus | None:
        return self.coordinator.data.get(self._zone_id)

    @property
    def available(self) -> bool:
        """Return if the amplifier answered for this zone."""
        return super().available and self._status is not None

    async def _async_command(self, method: str, *args) -> None:
        """Run a zone command of the amplifier."""
        await self.coordinator.async_command(
            self._zone_id, method, self._zone_id, *args
        )
