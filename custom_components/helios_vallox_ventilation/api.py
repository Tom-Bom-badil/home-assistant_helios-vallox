# This module is intentionally kept independent of Home Assistant and can also
# be executed directly for diagnostics and development.
#
# The transport layer uses serialx. Therefore, serialx must be installed when
# running this file standalone. Home Assistant-specific helpers or imports must
# not be added here.
#
# Supported connection targets include:
# - socket://host:port
# - /dev/ttyUSB...
# - /dev/serial/by-id/...
# - esphome://...
#
# The Vallox/Helios DIGIT protocol itself is implemented below and is not Modbus.

import argparse
import logging
import random
import threading
import time
from decimal import Decimal

import serialx

try:
    from .constants import ( # HA
        CONF_REGISTER_SET,
        REGISTER_SET_DEFAULT,
        NTC5K_TEMPERATURES,
        NTC5K_TEMPERATURES_PRECISE,
        BUS_ADDRESSES,
        FANSPEEDS,
        COMPONENT_FAULTS
    )
    from .constants.overrides import REGISTER_OVERRIDES, build_register_map
except ImportError:
    from constants import ( # Shell / CLI for testing
        CONF_REGISTER_SET,
        REGISTER_SET_DEFAULT,
        NTC5K_TEMPERATURES,
        NTC5K_TEMPERATURES_PRECISE,
        BUS_ADDRESSES,
        FANSPEEDS,
        COMPONENT_FAULTS
    )
    from constants.overrides import REGISTER_OVERRIDES, build_register_map


# CONSTS (seconds)
RS485_SOCKET_TIMEOUT = 1.0
RS485_RESPONSE_TIMEOUT = 1.0
RS485_SILENCE_TIME = 0.007
RS485_SILENCE_TIMEOUT = 1.0
RS485_SEND_RETRY_DELAY = 1.0

RS485_SEND_SLOT_ATTEMPTS = 5


class TransportError(Exception):
    """Raised when the serial transport is no longer usable."""


# Log major DEBUG messages as INFO in developer environment (replaced)
def log_debug_or_developer_info(logger, message, *args):
    """Log developer diagnostics as DEBUG."""
    logger.debug(message, *args)


class HeliosBase:

    ###### Init and Logging ####################################################

    def __init__(
        self,
        hass=None,
        ip=None,
        port=None,
        config_data=None,
        connection=None,
    ):
        self.logger = logging.getLogger(__name__)
        self._hass = hass
        self._ip = ip
        self._port = port
        # Register selection is separate from the calculation parameters.
        self._config_data = dict(config_data or {})
        register_set = self._config_data.pop(
            CONF_REGISTER_SET, REGISTER_SET_DEFAULT
        )
        if register_set not in REGISTER_OVERRIDES:
            self.logger.warning("Unknown register set %r; using default.", register_set)
        self._registers_and_coils = build_register_map(register_set)

        # Backward-compatible transition:
        # Existing HA config entries still provide IP + port. Convert them
        # internally to the serialx socket URL until the config flow is migrated.
        self._connection = connection
        if self._connection is None and ip is not None and port is not None:
            self._connection = f"socket://{ip}:{port}"

        self._serial = None
        self._lock = threading.Lock()
        self._all_values, self._cache = {}, {}


    def _logDebugOrDeveloperInfo(self, message, *args):
        log_debug_or_developer_info(self.logger, message, *args)


    ###### Exposed functions ###################################################


    # reads a single variable from the ventilation
    def readSingleValue(self, varname):
        self._lock.acquire()
        try:
            if not self._connect():
                return {}
            self._cache.pop(self._registers_and_coils[varname]["varid"], None)
            value = self._performRead(varname)
            return {varname: value}
        except TransportError as e:
            self.logger.error(f"Connection lost during single read: {e}")
            return {}
        except Exception as e:
            self.logger.error(f"Exception in _readSingleValue(): {e}")
            return {}
        finally:
            self._disconnect()
            self._lock.release()


    # reads all known variables from the ventilation
    def readAllValues(self):
        self._lock.acquire()
        try:
            if not self._connect():
                return {}
            self._all_values, self._cache = {}, {}
            start_time = time.time()
            for varname in self._registers_and_coils:
                value = self._performRead(varname)
                self._all_values[varname] = value
            self._all_values = self._addCalculationsToReadings(self._all_values)
            self._logDebugOrDeveloperInfo(f"Full read took {time.time() - start_time:.2f}s.")
            return self._all_values
        except TransportError as e:
            self.logger.error(f"Connection lost during full read: {e}")
            return {}
        except Exception as e:
            self.logger.error(f"Exception in _readAllValues(): {e}")
            return {}
        finally:
            self._disconnect()
            self._lock.release()


    # writes a single variable to the ventilation, including plausability checks
    def writeValue(self, varname, value, min_value=None, max_value=None):
        self._lock.acquire()
        try:
            if not self._connect() or not self._validateBeforeWrite(varname, value, min_value, max_value):
                return False
            return self._performWrite(varname, value)
        except TransportError as e:
            self.logger.error(f"Connection lost during write: {e}")
            return False
        except Exception as e:
            self.logger.error(f"Exception in _writeValue(): {e}")
            return False
        finally:
            self._disconnect()
            self._lock.release()


    # resets the service reminder like pressing '+' and '-' on the remote control
    def resetServiceReminder(self):
        self._lock.acquire()
        try:
            if not self._connect():
                return False
            service_interval = self._all_values.get("service_interval")
            current_a3 = self._cache.get(self._registers_and_coils["service_requested"]["varid"])
            if service_interval is None:
                self.logger.error("Service reminder reset failed: missing cached service_interval.")
                return False
            if current_a3 is None:
                self.logger.error("Service reminder reset failed: missing cached A3 value.")
                return False
            service_interval = int(service_interval)
            current_a3 = int(current_a3)
            # Clear only bit 7 (service reminder), preserve all other A3 indicator bits.
            new_a3 = current_a3 & ~(1 << self._registers_and_coils["service_requested"]["bitposition"])
            self._logDebugOrDeveloperInfo(
                "Resetting service reminder: service_interval=%s, A3 0x%02X -> 0x%02X",
                service_interval,
                current_a3,
                new_a3,
            )
            if not self._sendWriteSequence(
                "service_due_months",
                self._registers_and_coils["service_due_months"]["varid"],
                service_interval,
            ):
                return False
            if not self._sendWriteSequence(
                "reset_service_reminder",
                self._registers_and_coils["service_requested"]["varid"],
                new_a3,
            ):
                return False
            self._all_values["service_due_months"] = service_interval
            self._all_values["service_requested"] = False
            self._cache[self._registers_and_coils["service_requested"]["varid"]] = new_a3
            return True

        except TransportError as e:
            self.logger.error(
                f"Connection lost during service reminder reset: {e}"
            )
            return False
        except Exception as e:
            self.logger.error(f"Exception in resetServiceReminder(): {e}", exc_info=True)
            return False

        finally:
            self._disconnect()
            self._lock.release()



    ###### Internal functions (higher layers) ##################################


    # read from a single register, cache registers containing single bits ('coils')
    def _performRead(self, varname):
        varid = self._registers_and_coils[varname]["varid"]
        if self._registers_and_coils[varname]["type"] == "bit" and varid in self._cache:
            return self._convertFromRaw(varname, self._cache[varid])
        try:
            sender, receiver = BUS_ADDRESSES["_HA"], BUS_ADDRESSES["MB1"]
            retry_count, max_retries = 0, 10
            while retry_count < max_retries:
                # _sendTelegram() is the only place responsible for bus-silence.
                # If no free slot is available, _sendTelegram() waits/retries internally.
                if not self._sendTelegram(sender, receiver, 0, varid):
                    retry_count += 1
                    continue
                value = self._receiveTelegram(receiver, sender, varid)  # read response
                if value is not None:
                    if self._registers_and_coils[varname]["type"] == "bit":
                        self._cache[varid] = value
                    if retry_count > 1:  # log multiple re-reads (a single one is ok)
                        self._logDebugOrDeveloperInfo(f"Retries for {varname}: {retry_count}.")
                    return self._convertFromRaw(varname, value)
                retry_count += 1
                # if there are several HA instances running, reads may overlap each other
                # this blocking results in read times >300s and more - so lets de-sync them
                if retry_count == 5:
                    time.sleep(random.randint(1, 5))
            # give up, too many re-reads
            self.logger.error(f"Failed to read '{varname}' after {retry_count} attempts.")
            return None
        except TransportError:
            raise
        except Exception as e:
            self.logger.error(f"Exception in _performRead(): {e}")
            return None


    def _addCalculationsToReadings(self, all_values):
        # add fault text (if any)
        fault_number = all_values.get('fault_number')
        if fault_number is not None:
            all_values['fault_text'] = COMPONENT_FAULTS.get(fault_number, "none")

        # Effective fan speed is a read-only operating value, not a bus register.
        powerstate = all_values.get('powerstate')
        fanspeed = all_values.get('fanspeed')
        input_off = all_values.get('input_fan_off')
        output_off = all_values.get('output_fan_off')
        fans_stopped = powerstate is False or (
            powerstate is True and input_off is True and output_off is True
        )
        fans_running = powerstate is True and (
            input_off is False or output_off is False
        )

        all_values['effective_fanspeed'] = None
        if fans_stopped:
            all_values['effective_fanspeed'] = 0
        elif fans_running and type(fanspeed) is int and 1 <= fanspeed <= 8:
            all_values['effective_fanspeed'] = fanspeed

        # Clear stale efficiency before recalculating it from the temperatures.
        all_values['efficiency'] = None
        # add heat recovery and efficiency values (all temps required for this)
        keys = {
            'temperature_outdoor_air', 'temperature_supply_air',
            'temperature_extract_air', 'temperature_exhaust_air'
        }
        if keys.issubset(all_values) and all(all_values[k] is not None for k in keys):
            outdoor_air = all_values['temperature_outdoor_air']
            supply_air = all_values['temperature_supply_air']
            extract_air = all_values['temperature_extract_air']
            exhaust_air = all_values['temperature_exhaust_air']
            temperature_reduction = round(extract_air - exhaust_air, 1)
            temperature_gain = round(supply_air - outdoor_air, 1)
            temperature_balance = round(temperature_gain - temperature_reduction, 1)
            efficiency = 100
            # Calculate efficiency using integer tenths of a degree.
            delta = round((extract_air - outdoor_air) * 10)
            if delta != 0:  # prevent division by zero
                gain = round(temperature_gain * 10)
                efficiency = max(0, min(gain * 100 // delta, 100))
            all_values.update({
                'temperature_reduction': temperature_reduction,
                'temperature_gain': temperature_gain,
                'temperature_balance': temperature_balance,
                'efficiency': efficiency if fans_running else None
            })

        # No active heat recovery when the unit or both fans are switched off.
        if fans_stopped:
            all_values['efficiency'] = 0


        # Humidity sensor conversions (raw byte to %); add a max sensor
        try:
            rh1_raw = int(all_values.get("rh_sensor1_raw"))
            all_values["rh_sensor1"] = int((rh1_raw - 51) / 2.04)
        except (TypeError, ValueError):
            all_values["rh_sensor1"] = None
        try:
            rh2_raw = int(all_values.get("rh_sensor2_raw"))
            all_values["rh_sensor2"] = int((rh2_raw - 51) / 2.04)
        except (TypeError, ValueError):
            all_values["rh_sensor2"] = None
        rh_values = [
            value
            for value in (
                all_values.get("rh_sensor1"),
                all_values.get("rh_sensor2"),
            )
            if value is not None
        ]
        all_values["highest_humidity"] = max(rh_values) if rh_values else None


        # CO2 concentration (combine upper+lower byte); always receives max anyways
        try:
            co2_hi = int(all_values.get("co2_reading_upper_byte"))
            co2_lo = int(all_values.get("co2_reading_lower_byte"))
            all_values["co2_concentration"] = co2_hi * 256 + co2_lo
        except (TypeError, ValueError):
            all_values["co2_concentration"] = None


        # CO2 setting (combine upper + lower byte)
        try:
            co2_set_hi = int(all_values.get("co2_setting_upper_byte"))
            co2_set_lo = int(all_values.get("co2_setting_lower_byte"))
            all_values["co2_setting_value"] = co2_set_hi * 256 + co2_set_lo
        except (TypeError, ValueError):
            all_values["co2_setting_value"] = None


        # Dev/Testing only: Log once CO2/rH values, even without sensors installed
        if not getattr(self, "_optional_sensor_values_logged", False):
            self._logDebugOrDeveloperInfo(
                "Optional sensor values: "
                "rh1_raw=%r, rh1=%r, rh2_raw=%r, rh2=%r, "
                "co2_present=%r, co2_hi=%r, co2_lo=%r, co2=%r, "
                "co2_set_hi=%r, co2_set_lo=%r, co2_setting=%r",
                all_values.get("rh_sensor1_raw"),
                all_values.get("rh_sensor1"),
                all_values.get("rh_sensor2_raw"),
                all_values.get("rh_sensor2"),
                [all_values.get(f"co2_sensor{i}_present") for i in range(1, 6)],
                all_values.get("co2_reading_upper_byte"),
                all_values.get("co2_reading_lower_byte"),
                all_values.get("co2_concentration"),
                all_values.get("co2_setting_upper_byte"),
                all_values.get("co2_setting_lower_byte"),
                all_values.get("co2_setting_value"),
            )
            self._optional_sensor_values_logged = True


        # DIN airflow calculations and effective values (require config data)
        if self._config_data:
            # Keep decimal coefficients exact until the final integer truncation.
            area = Decimal(str(self._config_data.get('house_area', 0)))
            isolation = Decimal(str(self._config_data.get('isolation_factor', 0.3)))
            base_airflow = Decimal('-0.001') * (area ** 2) + Decimal('1.15') * area + 20
            all_values['din_airflow_moisture'] = int(isolation * base_airflow)
            all_values['din_airflow_reduced'] = int(Decimal('0.7') * base_airflow)
            all_values['din_airflow_normal'] = int(base_airflow)
            all_values['din_airflow_boost'] = int(Decimal('1.15') * base_airflow)


            # Effective airflow and electrical power (estimates)
            ac_motors = self._config_data.get('ac_motors', False)
            input_pct = all_values.get('input_fan_percent')
            output_pct = all_values.get('output_fan_percent')

            # Soft-off overrides individual fan states; AC fans ignore B0/B1.
            # Missing or invalid readings must not be interpreted as fan states.
            if powerstate is False or input_off is True:
                input_pct = 0
            elif powerstate is not True or input_off is not False:
                input_pct = None
            elif ac_motors:
                input_pct = 100
            elif type(input_pct) is not int or not 0 <= input_pct <= 100:
                input_pct = None

            if powerstate is False or output_off is True:
                output_pct = 0
            elif powerstate is not True or output_off is not False:
                output_pct = None
            elif ac_motors:
                output_pct = 100
            elif type(output_pct) is not int or not 0 <= output_pct <= 100:
                output_pct = None

            # Clear stale estimates when recalculating cached readings.
            all_values['effective_airflow'] = None
            all_values['electrical_power'] = None

            # A confirmed zero factor does not require the fan speed or table.
            if input_pct == 0 or output_pct == 0:
                all_values['effective_airflow'] = 0
            if input_pct == 0 and output_pct == 0:
                all_values['electrical_power'] = 0

            if input_pct is not None and output_pct is not None and type(fanspeed) is int:
                # Effective (balanced) airflow
                airflow_str = self._config_data.get('airflow_per_mode', '')
                if all_values['effective_airflow'] is None and airflow_str:
                    airflows = [int(x) for x in airflow_str.split(',')]
                    if 0 <= fanspeed < len(airflows):
                        all_values['effective_airflow'] = int(airflows[fanspeed] * min(input_pct, output_pct) / 100)

                # Combined fan power, assuming two equivalent fans
                power_str = self._config_data.get('power_per_mode', '')
                if all_values['electrical_power'] is None and power_str:
                    powers = [int(x) for x in power_str.split(',')]
                    if 0 <= fanspeed < len(powers):
                        all_values['electrical_power'] = int(powers[fanspeed] * (input_pct + output_pct) / 200)

        return all_values


    # write to a single register
    def _performWrite(self, varname, value):
        try:
            # preparations
            vardef = self._registers_and_coils[varname]
            if vardef["type"] == "bit":
                currentval = self._cache.get(vardef["varid"])
            else:
                currentval = None

            rawvalue = self._convertToRaw(varname, value, currentval)

            if rawvalue is None:
                self.logger.error(f"Writing failed: Cannot convert {value}.")
                return False

            register = vardef["varid"]

            self._logDebugOrDeveloperInfo(
                "Writing %s to %s: register=0x%02X, raw=0x%02X",
                value,
                varname,
                register,
                rawvalue,
            )

            if not self._sendWriteSequence(varname, register, rawvalue):
                return False

            self._all_values[varname] = self.normalizeWriteValue(varname, value)

            # update bit cache with the complete byte value
            if vardef["type"] == "bit":
                self._cache[register] = rawvalue

            return True

        except TransportError:
            raise
        except Exception as e:
            self.logger.error(f"Exception in _performWrite(): {e}")
            return False


    # send write sequence like the old, proven SmartHomeNG plugin:
    # 1) broadcast to all remote controls
    # 2) broadcast to all mainboards
    # 3) write directly to mainboard 1
    def _sendWriteSequence(self, varname, register, rawvalue):
        sender = BUS_ADDRESSES["_HA"]
        write_targets = (
            ("FB*", BUS_ADDRESSES["FB*"], False),
            ("MB*", BUS_ADDRESSES["MB*"], False),
            ("MB1", BUS_ADDRESSES["MB1"], True),
        )

        for target_name, receiver, repeat_checksum in write_targets:
            self._logDebugOrDeveloperInfo(
                "Sending %s to %s: register=0x%02X, raw=0x%02X",
                varname,
                target_name,
                register,
                rawvalue,
            )

            if not self._sendTelegram(
                sender,
                receiver,
                register,
                rawvalue,
                repeat_checksum=repeat_checksum,
            ):
                self.logger.error(
                    "Writing failed for '%s': no free RS485 slot available while sending to %s.",
                    varname,
                    target_name,
                )
                return False

        return True


    ###### Internal functions (lower layers) ###################################


    # connect to bus upon start and re-connect if needed
    def _connect(self):
        if self._serial is not None:
            try:
                if self._serial.is_open:
                    return True
            except Exception:
                pass

            try:
                self._serial.close()
            except Exception:
                pass

            self._serial = None

        if not self._connection:
            self.logger.error("Connection failed: no connection configured.")
            return False

        try:
            self._serial = serialx.serial_for_url(
                self._connection,
                baudrate=9600,
                parity=serialx.PARITY_NONE,
                stopbits=serialx.STOPBITS_ONE,
                byte_size=serialx.EIGHTBITS,
                read_timeout=RS485_SOCKET_TIMEOUT,
                write_timeout=RS485_SOCKET_TIMEOUT,
                connect_timeout=RS485_SOCKET_TIMEOUT,
            )
            self._serial.open()
            return True

        except Exception as e:
            self.logger.error(f"Connection failed: {e}")

            if self._serial is not None:
                try:
                    self._serial.close()
                except Exception:
                    pass

            self._serial = None
            return False


    # disconnect from bus
    def _disconnect(self):
        if self._serial is not None:
            self.logger.debug("Disconnecting.")

            try:
                self._serial.close()
            except Exception as e:
                self.logger.debug(
                    "Ignoring transport close error: %s",
                    e,
                )
            finally:
                self._serial = None


    # discover bus silence, return a free sending slot or a timeout
    def _syncWithRS485(self):
        gotSlot = False
        timeout = time.time() + RS485_SILENCE_TIMEOUT
        char = bytearray(1)

        while time.time() < timeout:
            try:
                received = self._serial.readinto(
                    char,
                    timeout=RS485_SILENCE_TIME,
                )

                if received:
                    # Data received: bus is busy. Discard the byte just like the
                    # previous socket implementation and start the silence timer
                    # again.
                    continue

                # No byte received during the complete silence interval:
                # the bus is quiet and we have a sending slot.
                gotSlot = True
                break

            except Exception as e:
                raise TransportError(
                    f"Transport error in _syncWithRS485: {e}"
                ) from e

        return gotSlot


    # return entity value from a raw int received from the bus
    def _convertFromRaw(self, varname, rawvalue):
        vardef = self._registers_and_coils[varname]
        conversion_map = {
            "temperature": lambda v: (
                NTC5K_TEMPERATURES_PRECISE[v]
                if varname in (
                    "temperature_outdoor_air",
                    "temperature_supply_air",
                    "temperature_extract_air",
                    "temperature_exhaust_air",
                )
                else int(NTC5K_TEMPERATURES[v])
            ),
            "fanspeed": lambda v: int(FANSPEEDS.get(v, 1)),
            "bit": lambda v: bool(v >> vardef["bitposition"] & 0x01),
            "dec": lambda v: int(v // 3) if varname == "defrost_hysteresis" else int(v),
            "rh_percent": lambda v: max(0, min(100, int(round((int(v) - 51) / 2.04))))
        }
        return conversion_map.get(vardef["type"], lambda _: None)(rawvalue)


    def normalizeWriteValue(self, varname, value):
        """Use the same value type for cached bit writes as for bus reads."""
        if self._registers_and_coils[varname]["type"] == "bit":
            return str(value).lower() in {"true", "1", "on"}
        return value


    # return a raw value from int/bool for writing to the bus
    def _convertToRaw(self, varname, value, currentval):
        vardef = self._registers_and_coils[varname]
        conversion_map = {
            "temperature": lambda v: int(NTC5K_TEMPERATURES.index(int(v))),
            "fanspeed": lambda v: int({v: k for k, v in FANSPEEDS.items()}.get(int(v), 0)),
            "bit": lambda v: currentval | (1 << vardef["bitposition"]) if self.normalizeWriteValue(varname, v)
                else currentval & ~(1 << vardef["bitposition"]),
            "dec": lambda v: int(v * 3) if varname == "defrost_hysteresis" else int(v),
            "rh_percent": lambda v: max(0x33, min(0xFF, int(round(float(v) * 2.04 + 51))))
        }
        return conversion_map.get(vardef["type"], lambda _: None)(value)


    # calculate a telegram checksum (last byte / byte 6 of each telegram)
    def _calculateCRC(self, telegram):
        sum = 0
        for c in telegram[:-1]:
            sum = sum + c
        return sum % 256


    # send a telegram to the RS485 (=register read request or register write)
    def _sendTelegram(self, sender, receiver, register, value, repeat_checksum=False):
        telegram = [0x01, sender, receiver, register, value, 0]
        telegram[5] = self._calculateCRC(telegram)

        if repeat_checksum:
            telegram.append(telegram[5])

        # Never send into active bus traffic.
        # If no free slot is found, wait once and try again.
        for attempt in range(RS485_SEND_SLOT_ATTEMPTS):
            if self._syncWithRS485():
                try:
                    data = memoryview(bytearray(telegram))
                    timeout = time.time() + RS485_SOCKET_TIMEOUT

                    # socket.sendall() guaranteed that the complete telegram was
                    # handed to the transport. Preserve that behaviour for serial
                    # transports, where write() may legally write fewer bytes.
                    while data:
                        remaining = timeout - time.time()

                        if remaining <= 0:
                            raise TimeoutError("Transport write timeout")

                        written = self._serial.write(
                            data,
                            timeout=remaining,
                        )

                        if written <= 0:
                            raise TimeoutError("Transport write timeout")

                        data = data[written:]

                    return True

                except Exception as e:
                    raise TransportError(
                        f"Transport error during send: {e}"
                    ) from e

            if attempt == 0:
                self.logger.debug(
                    "No free RS485 slot available. Retrying send in 1 second."
                )

            time.sleep(RS485_SEND_RETRY_DELAY)

        self.logger.error(
            "Sending failed: no free RS485 slot available after retry."
        )
        return False


    # read a telegram from RS485 (called after sending a register read request)
    def _receiveTelegram(self, sender, receiver, register):
        telegram = [0, 0, 0, 0, 0, 0]  # FIFO ring buffer
        timeout = time.time() + RS485_RESPONSE_TIMEOUT
        char = bytearray(1)

        while time.time() < timeout:
            try:
                remaining = timeout - time.time()

                if remaining <= 0:
                    break

                received = self._serial.readinto(
                    char,
                    timeout=remaining,
                )

                if not received:
                    continue

                byte = char[0]
                telegram.pop(0)  # delete oldest byte from the left
                telegram.append(byte)  # add newly read byte to the right

                if telegram[0] == 0x01:  # compare and return value if successful
                    if (
                        telegram[1] == sender
                        and telegram[2] == receiver
                        and telegram[3] == register
                        and telegram[5] == self._calculateCRC(telegram)
                    ):
                        return telegram[4]

            except Exception as e:
                raise TransportError(
                    f"Transport error during receive: {e}"
                ) from e

        self.logger.debug("Read timeout.")
        return None


    # Plausibility checks before writing to the bus
    def _validateBeforeWrite(self, varname, value, min_value=None, max_value=None):
        # Check for valid variable name
        if self._registers_and_coils.get(varname) is None:
            self.logger.error(f"Writing stopped: Invalid variable '{varname}'.")
            return False

        # Prevent writing to register 06h (may cause irrepairable damage)
        if self._registers_and_coils[varname]["varid"] == 0x06:
            self.logger.critical("Writing stopped: 06h writes are prohibited.")
            return False

        # Prevent writing read-only variables
        if self._registers_and_coils[varname]["write"] != True:
            self.logger.error(f"Writing stopped: '{varname}' is read-only.")
            return False

        # Make sure value is int or bool
        if not isinstance(value, (int, bool)):
            if self._registers_and_coils[varname]["type"] == "bit":
                if value in ['1', True, 'True', 'true', 'On', 'on', 'ON'] or \
                value in ['0', False, 'False', 'false', 'Off', 'off', 'OFF']:
                    self.logger.debug(f"Valid bool '{value}' detected.")
                else:
                    self.logger.error(f"Writing stopped: '{value}' is not a bool.")
                    return False
            else:
                self.logger.error(f"Writing stopped: '{value}' is not an integer.")
                return False

        # Check if value is within allowed limits
        if self._registers_and_coils[varname]["type"] != "bit" and min_value is not None and max_value is not None:
            min_value = int(min_value)
            max_value = int(max_value)
            self.logger.debug(f"Validating '{varname}': value={value}, min={min_value}, max={max_value}")

            if int(value) < min_value:
                self.logger.error(f"Writing stopped: {value} below min of {min_value}.")
                return False

            if int(value) > max_value:
                self.logger.error(f"Writing stopped: {value} above max of {max_value}.")
                return False

        return True


###### for CLI (command line) testing only #####################################


def main():
    parser = argparse.ArgumentParser(description="Test HeliosBase functions")

    parser.add_argument(
        "--connection",
        type=str,
        help=(
            "serialx connection target, e.g. socket://host:port, "
            "/dev/ttyUSB0 or esphome://..."
        ),
    )

    parser.add_argument(
        "--ip",
        type=str,
        help="IP address of the device (legacy shortcut)",
    )

    parser.add_argument(
        "--port",
        type=int,
        help="Port of the device (legacy shortcut)",
    )

    parser.add_argument(
        "--register-set",
        choices=list(REGISTER_OVERRIDES),
        default=REGISTER_SET_DEFAULT,
        help="Register profile used for the ventilation unit",
    )

    parser.add_argument("--read", type=str, help="Variable name to read")
    parser.add_argument("--readall", action="store_true", help="Read all values")

    parser.add_argument(
        "--write",
        nargs=2,
        metavar=("varname", "value"),
        help="Variable name and value to write",
    )

    args = parser.parse_args()

    config_data = {CONF_REGISTER_SET: args.register_set}
    if args.connection:
        helios = HeliosBase(connection=args.connection, config_data=config_data)
    elif args.ip is not None and args.port is not None:
        helios = HeliosBase(ip=args.ip, port=args.port, config_data=config_data)
    else:
        parser.error(
            "Either --connection or both --ip and --port must be specified."
        )

    if args.read:
        value = helios.readSingleValue(args.read)
        print(value)

    elif args.readall:
        values = helios.readAllValues()
        print(values)

    elif args.write:
        varname, value = args.write
        vardef = helios._registers_and_coils.get(varname)

        if vardef is not None:
            if (
                vardef["type"] == "bit"
                or vardef["type"] == "dec"
                or vardef["type"] == "fanspeed"
            ):
                value = int(value)
            elif vardef["type"] == "temperature":
                value = float(value)

        if helios.writeValue(varname, value):
            print(f"Successfully wrote {value} to {varname}")
        else:
            print(f"Failed to write {value} to {varname}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)
    main()
