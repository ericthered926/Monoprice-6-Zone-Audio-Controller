"""Balance, bass and treble levels of the Monoprice 6-Zone Amplifier."""
from homeassistant.components.number import NumberEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ZONES
from .coordinator import MonopriceConfigEntry, MonopriceCoordinator
from .entity import MonopriceEntity

PARALLEL_UPDATES = 1

# Control type, which is part of the unique id -> (maximum, icon)
CONTROLS = {
    "Balance": (20, "mdi:scale-balance"),
    "Bass": (14, "mdi:speaker"),
    "Treble": (14, "mdi:surround-sound"),
}


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MonopriceConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Monoprice 6-zone amplifier platform."""
    async_add_entities(
        MonopriceNumber(config_entry.runtime_data, zone_id, control_type)
        for zone_id in ZONES
        for control_type in CONTROLS
    )


class MonopriceNumber(MonopriceEntity, NumberEntity):
    """A level of a Monoprice amplifier zone."""

    _attr_native_min_value = 0
    _attr_native_step = 1

    def __init__(
        self, coordinator: MonopriceCoordinator, zone_id: int, control_type: str
    ) -> None:
        """Initialize the level."""
        super().__init__(coordinator, zone_id)
        self._key = control_type.lower()
        self._attr_unique_id = f"{self._attr_unique_id}_{control_type}"
        self._attr_name = f"{control_type} level"
        self._attr_native_max_value, self._attr_icon = CONTROLS[control_type]

    @property
    def native_value(self) -> int | None:
        """Return the current level."""
        return getattr(self._status, self._key, None)

    async def async_set_native_value(self, value: float) -> None:
        """Update the level."""
        await self._async_command(f"set_{self._key}", int(value))
