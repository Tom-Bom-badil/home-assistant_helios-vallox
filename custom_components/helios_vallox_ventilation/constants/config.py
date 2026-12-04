# Connection configuration
CONF_CONNECTION = "connection"

# Config keys for house / ventilation model
CONF_HOUSE_AREA = "house_area"
CONF_HOUSE_VOLUME = "house_volume"
CONF_ISOLATION_FACTOR = "isolation_factor"
CONF_AIRFLOW_PER_MODE = "airflow_per_mode"
CONF_MAX_AIRFLOW = "max_airflow"
CONF_POWER_PER_MODE = "power_per_mode"
CONF_MAX_POWER = "max_power"
CONF_HEATING_POWER = "heating_power"
CONF_DEVICE_MODEL = "device_model"
CUSTOM_MODEL = "Custom / Manual input"

# Fan motor type. DC units scale the configured per-speed tables by the
# input/output fan voltage settings (registers B0/B1); AC units ignore these
# settings (the controller's DC adjustment has no effect on AC fans).
# Entries without a stored fan type are DC (behaviour before fan types existed).
CONF_FAN_TYPE = "fan_type"
FAN_TYPE_AC = "ac"
FAN_TYPE_DC = "dc"
FAN_TYPES = [FAN_TYPE_DC, FAN_TYPE_AC]
DEFAULT_FAN_TYPE = FAN_TYPE_DC

# Number entities that only adjust DC fans; hidden for AC units.
DC_ONLY_NUMBER_KEYS = ("input_fan_percent", "output_fan_percent")
CONF_ENTITY_PREFIX = "entity_prefix"
DEFAULT_ENTITY_PREFIX = "Ventilation"

# Predefined device profiles
DEVICE_PRESETS = {
    CUSTOM_MODEL: {
        CONF_AIRFLOW_PER_MODE: "0,0,0,0,0,0,0,0",
        CONF_MAX_AIRFLOW: 0,
        CONF_POWER_PER_MODE: "0,0,0,0,0,0,0,0",
        CONF_MAX_POWER: 0,
        CONF_HEATING_POWER: 0,
        CONF_HOUSE_AREA: 0,
        CONF_HOUSE_VOLUME: 0,
        CONF_ISOLATION_FACTOR: 0.3,
    },
    "Vallox 90 SE": {
        CONF_AIRFLOW_PER_MODE: "43,86,107,129,158,187,231,276",
        CONF_MAX_AIRFLOW: 276,
        CONF_POWER_PER_MODE: "12,18,25,34,50,75,117,185",
        CONF_MAX_POWER: 185,
        CONF_HEATING_POWER: 900,
        CONF_HOUSE_AREA: 0,
        CONF_HOUSE_VOLUME: 0,
        CONF_ISOLATION_FACTOR: 0.3,
    },
    "Vallox 110 SE": {
        CONF_AIRFLOW_PER_MODE: "43,86,130,241,299,371,389,414",
        CONF_MAX_AIRFLOW: 414,
        CONF_POWER_PER_MODE: "7,13,19,56,112,156,181,218",
        CONF_MAX_POWER: 218,
        CONF_HEATING_POWER: 900,
        CONF_HOUSE_AREA: 0,
        CONF_HOUSE_VOLUME: 0,
        CONF_ISOLATION_FACTOR: 0.3,
    },
    # Vallox Digit SE (type B3500 SE): AC fans, 2 x 210 W / 0.92 A.
    # Power per fan speed: operating and maintenance manual 14.8.2008, p. 4.
    # Vallox documents two series for the same model: the technical manual
    # 11.4.2008, p. 3 lists 35,55,80,110,145,180,210,310 W. The newer series
    # matched an external power measurement on one installation.
    # Airflow: read from the technical manual's fan curves (p. 3); depends on
    # duct pressure, so treat it as a starting point for the installation.
    # Heating: 1000 W electric post-heater (VKL variant uses a water coil).
    "Vallox Digit SE": {
        CONF_AIRFLOW_PER_MODE: "65,115,162,209,270,306,349,414",
        CONF_MAX_AIRFLOW: 414,
        CONF_POWER_PER_MODE: "40,60,90,125,160,200,235,305",
        CONF_MAX_POWER: 305,
        CONF_HEATING_POWER: 1000,
        CONF_FAN_TYPE: FAN_TYPE_AC,
        CONF_HOUSE_AREA: 0,
        CONF_HOUSE_VOLUME: 0,
        CONF_ISOLATION_FACTOR: 0.3,
    },
    "ValloPlus 500 SE": {
        CONF_AIRFLOW_PER_MODE: "144,216,252,288,342,396,450,522",
        CONF_MAX_AIRFLOW: 522,
        CONF_POWER_PER_MODE: "35,50,70,90,125,180,260,340",
        CONF_MAX_POWER: 340,
        CONF_HEATING_POWER: 1000,
        CONF_HOUSE_AREA: 0,
        CONF_HOUSE_VOLUME: 0,
        CONF_ISOLATION_FACTOR: 0.3,
    },
    "Helios EC200 Pro": {
        CONF_AIRFLOW_PER_MODE: "45,70,105,125,155,195,225,280",
        CONF_MAX_AIRFLOW: 280,
        CONF_POWER_PER_MODE: "10,14,18,22,32,42,62,98",
        CONF_MAX_POWER: 98,
        CONF_HEATING_POWER: 1000,
        CONF_HOUSE_AREA: 0,
        CONF_HOUSE_VOLUME: 0,
        CONF_ISOLATION_FACTOR: 0.3,
    },
    "Helios EC300 Pro": {
        CONF_AIRFLOW_PER_MODE: "105,165,195,240,270,305,335,360",
        CONF_MAX_AIRFLOW: 360,
        CONF_POWER_PER_MODE: "20,36,50,72,92,130,160,194",
        CONF_MAX_POWER: 194,
        CONF_HEATING_POWER: 1000,
        CONF_HOUSE_AREA: 0,
        CONF_HOUSE_VOLUME: 0,
        CONF_ISOLATION_FACTOR: 0.3,
    },
}
