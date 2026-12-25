"""Status sensors of the Monoprice 6-Zone Amplifier."""
from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ZONES
from .coordinator import MonopriceConfigEntry, MonopriceCoordinator
from .entity import MonopriceEntity

# Name, which is part of the unique id -> (status field, on, off, icon)
SENSORS = {
    "Keypad": ("keypad", "Connected", "Disconnected", "mdi:dialpad"),
    "Public Anouncement": ("pa", "On", "Off", "mdi:bullhorn"),
    "Do Not Disturb": ("do_not_disturb", "On", "Off", "mdi:weather-night"),
}


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MonopriceConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Monoprice 6-zone amplifier platform."""
    async_add_entities(
        MonopriceSensor(config_entry.runtime_data, zone_id, sensor_type)
        for zone_id in ZONES
        for sensor_type in SENSORS
    )


class MonopriceSensor(MonopriceEntity, SensorEntity):
    """A status of a Monoprice amplifier zone."""

    def __init__(
        self, coordinator: MonopriceCoordinator, zone_id: int, sensor_type: str
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, zone_id)
        self._attr_unique_id = f"{self._attr_unique_id}_{sensor_type}"
        self._attr_name = sensor_type
        self._key, self._on, self._off, self._attr_icon = SENSORS[sensor_type]

    @property
    def native_value(self) -> str | None:
        """Return the current status."""
        if self._status is None:
            return None
        return self._on if getattr(self._status, self._key) else self._off
