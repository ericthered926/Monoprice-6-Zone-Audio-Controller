"""Support for interfacing with Monoprice 6 zone home audio controller."""
from homeassistant import core
from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_SOURCES, ZONES
from .coordinator import MonopriceConfigEntry
from .entity import MonopriceEntity

MAX_VOLUME = 38
# The amplifier has no sound modes, they are bass level presets
SOUND_MODE_BASS = {"Normal": 7, "High Bass": 12, "Medium Bass": 10, "Low Bass": 3}
BASS_SOUND_MODE = {bass: mode for mode, bass in SOUND_MODE_BASS.items()}
PARALLEL_UPDATES = 1


@core.callback
def _get_sources_from_dict(data):
    sources_config = data[CONF_SOURCES]
    source_id_name = {int(index): name for index, name in sources_config.items()}
    source_name_id = {v: k for k, v in source_id_name.items()}
    source_names = sorted(source_name_id.keys(), key=lambda v: source_name_id[v])

    return [source_id_name, source_name_id, source_names]


@core.callback
def _get_sources(config_entry):
    if CONF_SOURCES in config_entry.options:
        data = config_entry.options
    else:
        data = config_entry.data
    return _get_sources_from_dict(data)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MonopriceConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Monoprice 6-zone amplifier platform."""
    sources = _get_sources(config_entry)
    async_add_entities(
        MonopriceZone(config_entry.runtime_data, sources, zone_id) for zone_id in ZONES
    )


class MonopriceZone(MonopriceEntity, MediaPlayerEntity):
    """Representation of a Monoprice amplifier zone."""

    _attr_device_class = MediaPlayerDeviceClass.RECEIVER
    _attr_supported_features = (
        MediaPlayerEntityFeature.VOLUME_MUTE
        | MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.SELECT_SOURCE
        | MediaPlayerEntityFeature.SELECT_SOUND_MODE
    )
    _attr_name = None
    _attr_sound_mode_list = list(SOUND_MODE_BASS)

    def __init__(self, coordinator, sources, zone_id):
        """Initialize new zone."""
        super().__init__(coordinator, zone_id)
        # dict source_id -> source name
        self._source_id_name = sources[0]
        # dict source name -> source_id
        self._source_name_id = sources[1]
        # ordered list of all source names
        self._attr_source_list = sources[2]

    @property
    def state(self) -> MediaPlayerState | None:
        """Return if the zone is on."""
        if self._status is None:
            return None
        return MediaPlayerState.ON if self._status.power else MediaPlayerState.OFF

    @property
    def volume_level(self) -> float | None:
        """Return the volume level, range 0..1."""
        return self._status.volume / MAX_VOLUME if self._status else None

    @property
    def is_volume_muted(self) -> bool | None:
        """Return if the zone is muted."""
        return self._status.mute if self._status else None

    @property
    def source(self) -> str | None:
        """Return the name of the current source."""
        return self._source_id_name.get(self._status.source) if self._status else None

    @property
    def sound_mode(self) -> str | None:
        """Return the sound mode matching the bass level."""
        return BASS_SOUND_MODE.get(self._status.bass) if self._status else None

    @property
    def media_title(self):
        """Return the current source as medial title."""
        return self.source

    async def snapshot(self) -> None:
        """Save zone's current state."""
        await self.coordinator.async_snapshot(self._zone_id)

    async def restore(self) -> None:
        """Restore saved state."""
        await self.coordinator.async_restore(self._zone_id)

    async def async_select_source(self, source: str) -> None:
        """Set input source."""
        if source not in self._source_name_id:
            return
        await self._async_command("set_source", self._source_name_id[source])

    async def async_turn_on(self) -> None:
        """Turn the media player on."""
        await self._async_command("set_power", True)

    async def async_turn_off(self) -> None:
        """Turn the media player off."""
        await self._async_command("set_power", False)

    async def async_mute_volume(self, mute: bool) -> None:
        """Mute (true) or unmute (false) media player."""
        await self._async_command("set_mute", mute)

    async def async_set_volume_level(self, volume: float) -> None:
        """Set volume level, range 0..1."""
        await self._async_command("set_volume", round(volume * MAX_VOLUME))

    async def async_volume_up(self) -> None:
        """Volume up the media player."""
        if self._status is not None:
            await self._async_command(
                "set_volume", min(self._status.volume + 1, MAX_VOLUME)
            )

    async def async_volume_down(self) -> None:
        """Volume down media player."""
        if self._status is not None:
            await self._async_command("set_volume", max(self._status.volume - 1, 0))

    async def set_balance(self, level: int) -> None:
        """Set balance level."""
        await self._async_command("set_balance", level)

    async def set_bass(self, level: int) -> None:
        """Set bass level."""
        await self._async_command("set_bass", level)

    async def set_treble(self, level: int) -> None:
        """Set treble level."""
        await self._async_command("set_treble", level)

    async def async_select_sound_mode(self, sound_mode: str) -> None:
        """Switch the sound mode of the entity."""
        if sound_mode not in SOUND_MODE_BASS:
            return
        await self._async_command("set_bass", SOUND_MODE_BASS[sound_mode])
