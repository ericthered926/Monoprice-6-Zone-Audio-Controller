"""Do not disturb switch of the Monoprice 6-Zone Amplifier."""
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ZONES
from .coordinator import MonopriceConfigEntry, MonopriceCoordinator
from .entity import MonopriceEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MonopriceConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Monoprice 6-zone amplifier platform."""
    async_add_entities(
        MonopriceDoNotDisturb(config_entry.runtime_data, zone_id) for zone_id in ZONES
    )


class MonopriceDoNotDisturb(MonopriceEntity, SwitchEntity):
    """The do not disturb setting of a Monoprice amplifier zone."""

    _attr_name = "Do Not Disturb"
    _attr_icon = "mdi:weather-night"

    def __init__(self, coordinator: MonopriceCoordinator, zone_id: int) -> None:
        """Initialize the switch."""
        super().__init__(coordinator, zone_id)
        self._attr_unique_id = f"{self._attr_unique_id}_Do Not Disturb"

    @property
    def is_on(self) -> bool | None:
        """Return if do not disturb is on."""
        return getattr(self._status, "do_not_disturb", None)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn do not disturb on."""
        await self.coordinator.async_set_do_not_disturb(self._zone_id, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn do not disturb off."""
        await self.coordinator.async_set_do_not_disturb(self._zone_id, False)
