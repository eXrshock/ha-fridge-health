"""Constants for Fridge Health."""

from homeassistant.const import Platform

DOMAIN = "fridge_health"

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.SENSOR,
]

CONF_POWER = "power"
CONF_ENERGY = "energy"
CONF_ROOM = "room"
CONF_FRIDGE_TEMP = "fridge_temp"
CONF_FREEZER_TEMP = "freezer_temp"
CONF_FRIDGE_DOOR = "fridge_door"
CONF_FREEZER_DOOR = "freezer_door"
CONF_SHARED_DOOR = "shared_door"

CONF_THRESHOLD = "threshold"
CONF_NOTICE = "notice"
CONF_WARNING = "warning"
CONF_CORRECTION = "correction"
CONF_NOTIFY = "notify"

DEFAULTS = {
    CONF_THRESHOLD: 30,
    CONF_NOTICE: 15,
    CONF_WARNING: 30,
    CONF_CORRECTION: 9,
    CONF_NOTIFY: [],
}
