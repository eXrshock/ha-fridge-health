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
CONF_ALERTS = "alerts"
CONF_DOOR_MINUTES = "door_minutes"
CONF_FRIDGE_LIMIT = "fridge_limit"
CONF_FREEZER_LIMIT = "freezer_limit"
CONF_WARM_MINUTES = "warm_minutes"
CONF_SENSOR_MINUTES = "sensor_minutes"

ALERT_CONDITION = "condition"
ALERT_INFO = "info"
ALERT_DOOR = "door"
ALERT_WARM = "warm"
ALERT_SENSOR = "sensor"
ALERTS = [ALERT_CONDITION, ALERT_INFO, ALERT_DOOR, ALERT_WARM, ALERT_SENSOR]

DEFAULTS = {
    CONF_THRESHOLD: 30,
    CONF_NOTICE: 15,
    CONF_WARNING: 30,
    CONF_CORRECTION: 9,
    CONF_NOTIFY: [],
    CONF_ALERTS: ALERTS,
    CONF_DOOR_MINUTES: 5,
    CONF_FRIDGE_LIMIT: 10,
    CONF_FREEZER_LIMIT: -10,
    CONF_WARM_MINUTES: 60,
    CONF_SENSOR_MINUTES: 60,
}
