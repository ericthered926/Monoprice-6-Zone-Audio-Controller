"""Constants for the Monoprice 6-Zone Amplifier Media Player component."""
from serialx import SerialException

DOMAIN = "monoprice_custom"

# Up to three units with six zones each: 11-16, 21-26 and 31-36
ZONES = tuple(unit * 10 + zone for unit in range(1, 4) for zone in range(1, 7))

CONF_SOURCES = "sources"

CONF_SOURCE_1 = "source_1"
CONF_SOURCE_2 = "source_2"
CONF_SOURCE_3 = "source_3"
CONF_SOURCE_4 = "source_4"
CONF_SOURCE_5 = "source_5"
CONF_SOURCE_6 = "source_6"

CONF_NOT_FIRST_RUN = "not_first_run"

SERVICE_SNAPSHOT = "snapshot"
SERVICE_RESTORE = "restore"
SERVICE_SET_BALANCE = "set_balance"
SERVICE_SET_BASS = "set_bass"
SERVICE_SET_TREBLE = "set_treble"

ATTR_BALANCE = "level"
ATTR_BASS = "level"
ATTR_TREBLE = "level"

# serialx raises OSError (missing, busy, unplugged, timed out) for most failures
SERIAL_ERRORS = (OSError, SerialException)
