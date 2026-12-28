import array

# domain
DOMAIN = "helios_vallox_ventilation"


# fmt: off
# NTC5K temperature mapping based on the original Vallox table.
NTC5K_TEMPERATURES = array.array(
    "i",
    [
        -74,-70,-66,-62,-59,-56,-54,-52,-50,-48,-47,-46,-44,-43,-42,-41,-40,-39,-38,-37,-36,
        -35,-34,-33,-33,-32,-31,-30,-30,-29,-28,-28,-27,-27,-26,-25,-25,-24,-24,-23,-23,-22,
        -22,-21,-21,-20,-20,-19,-19,-19,-18,-18,-17,-17,-16,-16,-16,-15,-15,-14,-14,-14,-13,
        -13,-12,-12,-12,-11,-11,-11,-10,-10,-9,-9,-9,-8,-8,-8,-7,-7,-7,-6,-6,-6,-5,-5,-5,-4,
        -4,-4,-3,-3,-3,-2,-2,-2,-1,-1,-1,-1,0,0,0,1,1,1,2,2,2,3,3,3,4,4,4,5,5,5,5,6,6,6,7,7,
        7,8,8,8,9,9,9,10,10,10,11,11,11,12,12,12,13,13,13,14,14,14,15,15,15,16,16,16,17,17,
        18,18,18,19,19,19,20,20,21,21,21,22,22,22,23,23,24,24,24,25,25,26,26,27,27,27,28,28,
        29,29,30,30,31,31,32,32,33,33,34,34,35,35,36,36,37,37,38,38,39,40,40,41,41,42,43,43,
        44,45,45,46,47,48,48,49,50,51,52,53,53,54,55,56,57,59,60,61,62,63,65,66,68,69,71,73,
        75,77,79,81,82,86,90,93,97,100,100,100,100,100,100,100,100,100
    ]
)

# Interpolated NTC5K temperature mapping.
# All 256 values round back to their original integer temperatures.
NTC5K_TEMPERATURES_PRECISE = array.array("d", [
    -74.0,-70.0,-66.0,-62.0,-59.0,-56.0,-54.0,-52.0,-50.0,-48.0,-47.0,-46.0,-44.0,-43.0,-42.0,-41.0,
    -40.0,-39.0,-38.0,-37.0,-36.0,-35.0,-34.0,-33.3,-32.7,-32.0,-31.0,-30.3,-29.7,-29.0,-28.3,-27.7,
    -27.3,-26.7,-26.0,-25.3,-24.7,-24.2,-23.8,-23.2,-22.8,-22.2,-21.8,-21.2,-20.7,-20.2,-19.8,-19.4,
    -19.0,-18.6,-18.2,-17.8,-17.2,-16.8,-16.4,-16.0,-15.6,-15.2,-14.8,-14.4,-14.0,-13.6,-13.2,-12.8,
    -12.4,-12.0,-11.7,-11.3,-11.0,-10.6,-10.2, -9.8, -9.4, -9.0, -8.7, -8.3, -8.0, -7.7, -7.3, -7.0,
     -6.7, -6.3, -6.0, -5.7, -5.3, -5.0, -4.7, -4.3, -4.0, -3.7, -3.3, -3.0, -2.7, -2.3, -2.0, -1.7,
     -1.4, -1.1, -0.9, -0.6, -0.3,  0.0,  0.3,  0.7,  1.0,  1.3,  1.7,  2.0,  2.3,  2.7,  3.0,  3.3,
      3.7,  4.0,  4.3,  4.6,  4.9,  5.1,  5.4,  5.7,  6.0,  6.3,  6.7,  7.0,  7.3,  7.7,  8.0,  8.3,
      8.7,  9.0,  9.3,  9.7, 10.0, 10.3, 10.7, 11.0, 11.3, 11.7, 12.0, 12.3, 12.7, 13.0, 13.3, 13.7,
     14.0, 14.3, 14.7, 15.0, 15.3, 15.7, 16.0, 16.4, 16.8, 17.2, 17.6, 18.0, 18.3, 18.7, 19.0, 19.4,
     19.8, 20.2, 20.6, 21.0, 21.3, 21.7, 22.0, 22.4, 22.8, 23.2, 23.6, 24.0, 24.4, 24.8, 25.2, 25.8,
     26.2, 26.6, 27.0, 27.4, 27.8, 28.2, 28.7, 29.2, 29.8, 30.2, 30.8, 31.2, 31.8, 32.2, 32.8, 33.2,
     33.8, 34.2, 34.8, 35.2, 35.8, 36.2, 36.8, 37.2, 37.7, 38.3, 39.0, 39.7, 40.3, 40.7, 41.3, 42.0,
     42.7, 43.3, 44.0, 44.7, 45.3, 46.0, 47.0, 47.7, 48.3, 49.0, 50.0, 51.0, 52.0, 52.7, 53.3, 54.0,
     55.0, 56.0, 57.0, 59.0, 60.0, 61.0, 62.0, 63.0, 65.0, 66.0, 68.0, 69.0, 71.0, 73.0, 75.0, 77.0,
     79.0, 81.0, 82.0, 86.0, 90.0, 93.0, 97.0,100.0,100.0,100.0,100.0,100.0,100.0,100.0,100.0,100.0,
])
# fmt: on

# mapping for valid senders / receivers
BUS_ADDRESSES = {
    "MB*": 0x10,  # all mainboards
    "MB1": 0x11,  # mainboard 1
    "FB*": 0x20,  # alle remote controls
    "FB1": 0x21,  # remote control 1
    "LON": 0x28,  # LON bus module (if any)
    "_HA": 0x2E,  # this HA Python script; we are simulating a remote
    "_SH": 0x2F,  # SmartHomeNG Python script; also simulating a remote
}

# mapping bits to fan speeds
FANSPEEDS = {1: 1, 3: 2, 7: 3, 15: 4, 31: 5, 63: 6, 127: 7, 255: 8}

# mapping error messages / faults
COMPONENT_FAULTS = {
    0: "none",
    5: "supply_air_sensor_fault",
    6: "co2_alarm",
    7: "outdoor_air_sensor_fault",
    8: "exhaust_air_sensor_fault",
    9: "water_coil_frost_warning",
    10: "extract_air_sensor_fault",
}
# mapping for registers and coils
REGISTERS_AND_COILS = {
    # Current fanspeed (EC300Pro: 1..8)
    "fanspeed": {
        "varid": 0x29,
        "type": "fanspeed",
        "bitposition": -1,
        "read": True,
        "write": True,
    },
    # Fanspeed after switching on
    "initial_fanspeed": {
        "varid": 0xA9,
        "type": "fanspeed",
        "bitposition": -1,
        "read": True,
        "write": True,
    },
    # Maximum settable fanspeed
    "max_fanspeed": {
        "varid": 0xA5,
        "type": "fanspeed",
        "bitposition": -1,
        "read": True,
        "write": True,
    },
    # NTC5K sensors: outside air temperature
    "temperature_outdoor_air": {
        "varid": 0x32,
        "type": "temperature",
        "bitposition": -1,
        "read": True,
        "write": False,
    },
    # NTC5K sensors: supply air temperature
    "temperature_supply_air": {
        "varid": 0x35,
        "type": "temperature",
        "bitposition": -1,
        "read": True,
        "write": False,
    },
    # NTC5K sensors: return air temperature
    "temperature_extract_air": {
        "varid": 0x34,
        "type": "temperature",
        "bitposition": -1,
        "read": True,
        "write": False,
    },
    # NTC5K sensors: discharge air temperature
    "temperature_exhaust_air": {
        "varid": 0x33,
        "type": "temperature",
        "bitposition": -1,
        "read": True,
        "write": False,
    },
    # Current post-heating target temperature on the NTC sensor scale
    "post_heating_target": {
        "varid": 0x57,
        "type": "temperature",
        "bitposition": -1,
        "read": True,
        "write": False,
    },
    # various coils in register 0xA3 that are displayed on the remote controls (0..3 read/write, 4..7 readonly)
    # FB LED1: on/off Caution: Remotes will not be switched back on automatically; initial_fanspeed set if done manually.
    "powerstate": {
        "varid": 0xA3,
        "type": "bit",
        "bitposition": 0,
        "read": True,
        "write": True,
    },
    # FB LED2: CO2 warning
    "co2_indicator": {
        "varid": 0xA3,
        "type": "bit",
        "bitposition": 1,
        "read": True,
        "write": True,
    },
    # FB LED3: Humidity warning
    "rh_indicator": {
        "varid": 0xA3,
        "type": "bit",
        "bitposition": 2,
        "read": True,
        "write": True,
    },
    # FB LED4: 0 = summer mode with bypass, 1 = wintermode with heat regeneration (LED is on in winter mode)
    "winter_mode": {
        "varid": 0xA3,
        "type": "bit",
        "bitposition": 3,
        "read": True,
        "write": True,
    },
    # FB icon 1: "Clean filter" warning
    "clean_filter": {
        "varid": 0xA3,
        "type": "bit",
        "bitposition": 4,
        "read": True,
        "write": False,
    },
    # FB icon 2: Post-heating active
    "post_heating_on": {
        "varid": 0xA3,
        "type": "bit",
        "bitposition": 5,
        "read": True,
        "write": False,
    },
    # FB icon 3: Error / fault
    "fault_detected": {
        "varid": 0xA3,
        "type": "bit",
        "bitposition": 6,
        "read": True,
        "write": False,
    },
    # FB icon 4: Service request
    "service_requested": {
        "varid": 0xA3,
        "type": "bit",
        "bitposition": 7,
        "read": True,
        "write": False,
    },
    # Summer mode: Activate bypass from this temperature onwards if fresh air °C (outside) < extract air °C (inside)
    "bypass_setpoint": {
        "varid": 0xAF,
        "type": "temperature",
        "bitposition": -1,
        "read": True,
        "write": True,
    },
    # Post-heating setpoint on the NTC sensor scale
    "post_heating_setpoint": {
        "varid": 0xA4,
        "type": "temperature",
        "bitposition": -1,
        "read": True,
        "write": True,
    },
    # Pre-heating activation temperature on the NTC sensor scale
    "preheat_setpoint": {
        "varid": 0xA7,
        "type": "temperature",
        "bitposition": -1,
        "read": True,
        "write": True,
    },
    # Pre / post heating is off (0) / on (1)
    "preheat_status": {
        "varid": 0x70,
        "type": "bit",
        "bitposition": 7,
        "read": True,
        "write": True,
    },
    # Frost protection - switch off fresh air ventilator and heating below this temperature; -6 ... +15°C
    "defrost_setpoint": {
        "varid": 0xA8,
        "type": "temperature",
        "bitposition": -1,
        "read": True,
        "write": True,
    },
    # Frost protection hysteresis - when to switch it on again (defrost_setpoint + (this_value/3)) --> 0x03 = 1°C
    "defrost_hysteresis": {
        "varid": 0xB2,
        "type": "dec",
        "bitposition": -1,
        "read": True,
        "write": True,
    },
    # Boost mode: 0=fireplace  (ignition - no exhaust air in the first 15 minutes of boost); 1=normal boost mode
    "boost_mode": {
        "varid": 0xAA,
        "type": "bit",
        "bitposition": 5,
        "read": True,
        "write": True,
    },
    # Switch boost on for 45 minutes (set to 1; will be reset by mainboard automatically)
    "activate_boost": {
        "varid": 0x71,
        "type": "bit",
        "bitposition": 5,
        "read": True,
        "write": True,
    },
    # Current boost status (off/on)
    "boost_status": {
        "varid": 0x71,
        "type": "bit",
        "bitposition": 6,
        "read": True,
        "write": False,
    },
    # Remaining minutes of boost if on
    "boost_remaining": {
        "varid": 0x79,
        "type": "dec",
        "bitposition": -1,
        "read": True,
        "write": False,
    },
    # I/O port 0x08: read-only status bits and writable fan-off flags
    "bypass_damper_position": {
        "varid": 0x08,
        "type": "bit",
        "bitposition": 1,
        "read": True,
        "write": False,
    },
    "fault_relay": {
        "varid": 0x08,
        "type": "bit",
        "bitposition": 2,
        "read": True,
        "write": False,
    },
    # Fresh air vetilator off; set to 1 to switch off; requires to be set twice
    "input_fan_off": {
        "varid": 0x08,
        "type": "bit",
        "bitposition": 3,
        "read": True,
        "write": True,
    },
    "preheating_on": {
        "varid": 0x08,
        "type": "bit",
        "bitposition": 4,
        "read": True,
        "write": False,
    },
    # Exhaust air vetilator off; set to 1 to switch off; requires to be set twice
    "output_fan_off": {
        "varid": 0x08,
        "type": "bit",
        "bitposition": 5,
        "read": True,
        "write": True,
    },
    "external_boost_switch": {
        "varid": 0x08,
        "type": "bit",
        "bitposition": 6,
        "read": True,
        "write": False,
    },
    # rpm of fresh air ventilator (65...100% - pneumatic calibration; default=100)
    "input_fan_percent": {
        "varid": 0xB0,
        "type": "dec",
        "bitposition": -1,
        "read": True,
        "write": True,
    },
    # rpm of exhaust air ventilator (65...100% - pneumatic calibration; default=100)
    "output_fan_percent": {
        "varid": 0xB1,
        "type": "dec",
        "bitposition": -1,
        "read": True,
        "write": True,
    },
    # Service reminder interval in months (used after reset f service reminder)
    "service_interval": {
        "varid": 0xA6,
        "type": "dec",
        "bitposition": -1,
        "read": True,
        "write": True,
    },
    # Remaining months for current service reminder
    "service_due_months": {
        "varid": 0xAB,
        "type": "dec",
        "bitposition": -1,
        "read": True,
        "write": True,
    },
    # Error / fault register. 0 = no fault. see COMPONENT_FAULTS above
    "fault_number": {
        "varid": 0x36,
        "type": "dec",
        "bitposition": -1,
        "read": True,
        "write": False,
    },
    # Current mA/voltage input signal, raw scale 00H...FFH
    "analog_input": {
        "varid": 0x2E,
        "type": "dec",
        "bitposition": -1,
        "read": True,
        "write": False,
    },
    # Humidity reading sensor 1. 33H = 0% RH FFH = 100% RH
    "rh_sensor1_raw": {
        "varid": 0x2F,
        "type": "dec",
        "bitposition": -1,
        "read": True,
        "write": False,
    },
    # Humidity reading sensor 2. 33H = 0% RH FFH = 100% RH
    "rh_sensor2_raw": {
        "varid": 0x30,
        "type": "dec",
        "bitposition": -1,
        "read": True,
        "write": False,
    },
    # Humidity control mode: Automatic humidity level search (0 = manual/off, 1 = automatic/on)
    "humidity_control_mode": {
        "varid": 0xAA,
        "type": "bit",
        "bitposition": 4,
        "read": True,
        "write": True,
    },
    # Basic humidity level: AE: 33H = 0% RH, FFH = 100% RH, formula (x-51)/2.04
    "basic_humidity_level": {
        "varid": 0xAE,
        "type": "rh_percent",
        "bitposition": -1,
        "read": True,
        "write": True,
    },
    # CO2 - installed sensors
    "co2_sensor1_present": {
        "varid": 0x2D,
        "type": "bit",
        "bitposition": 1,
        "read": True,
        "write": False,
    },
    "co2_sensor2_present": {
        "varid": 0x2D,
        "type": "bit",
        "bitposition": 2,
        "read": True,
        "write": False,
    },
    "co2_sensor3_present": {
        "varid": 0x2D,
        "type": "bit",
        "bitposition": 3,
        "read": True,
        "write": False,
    },
    "co2_sensor4_present": {
        "varid": 0x2D,
        "type": "bit",
        "bitposition": 4,
        "read": True,
        "write": False,
    },
    "co2_sensor5_present": {
        "varid": 0x2D,
        "type": "bit",
        "bitposition": 5,
        "read": True,
        "write": False,
    },
    # CO2 - measurements
    "co2_reading_upper_byte": {
        "varid": 0x2B,
        "type": "dec",
        "bitposition": -1,
        "read": True,
        "write": False,
    },
    "co2_reading_lower_byte": {
        "varid": 0x2C,
        "type": "dec",
        "bitposition": -1,
        "read": True,
        "write": False,
    },
    "co2_setting_upper_byte": {
        "varid": 0xB3,
        "type": "dec",
        "bitposition": -1,
        "read": True,
        "write": True,
    },
    "co2_setting_lower_byte": {
        "varid": 0xB4,
        "type": "dec",
        "bitposition": -1,
        "read": True,
        "write": True,
    },
    # CO2 - alarm
    "co2_alarm": {
        "varid": 0x6D,
        "type": "bit",
        "bitposition": 6,
        "read": True,
        "write": False,
    },
}
