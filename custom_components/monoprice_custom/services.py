"""Services for the Monoprice 6-Zone Amplifier integration."""
import voluptuous as vol

from homeassistant.components.media_player import DOMAIN as MEDIA_PLAYER_DOMAIN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import service

from .const import (
    ATTR_BALANCE,
    ATTR_BASS,
    ATTR_TREBLE,
    DOMAIN,
    SERVICE_RESTORE,
    SERVICE_SET_BALANCE,
    SERVICE_SET_BASS,
    SERVICE_SET_TREBLE,
    SERVICE_SNAPSHOT,
)

# Service names double as the MonopriceZone method names.
SERVICE_SCHEMAS = {
    SERVICE_SNAPSHOT: None,
    SERVICE_RESTORE: None,
    SERVICE_SET_BALANCE: {
        vol.Optional(ATTR_BALANCE, default=10): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=21)
        )
    },
    SERVICE_SET_BASS: {
        vol.Optional(ATTR_BASS, default=7): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=15)
        )
    },
    SERVICE_SET_TREBLE: {
        vol.Optional(ATTR_TREBLE, default=7): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=15)
        )
    },
}


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the media player entity services."""
    for name, schema in SERVICE_SCHEMAS.items():
        service.async_register_platform_entity_service(
            hass,
            DOMAIN,
            name,
            entity_domain=MEDIA_PLAYER_DOMAIN,
            schema=schema,
            func=name,
        )
