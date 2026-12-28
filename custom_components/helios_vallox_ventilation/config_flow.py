import logging

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    SerialPortSelector,
)
from homeassistant.util import slugify

from .api import HeliosBase
from .constants import (
    CONF_AC_MOTORS,
    CONF_AIRFLOW_PER_MODE,
    CONF_CONNECTION,
    CONF_DEVICE_MODEL,
    CONF_ENTITY_PREFIX,
    CONF_HEATING_POWER,
    CONF_HOUSE_AREA,
    CONF_HOUSE_VOLUME,
    CONF_ISOLATION_FACTOR,
    CONF_MAX_AIRFLOW,
    CONF_MAX_POWER,
    CONF_POWER_PER_MODE,
    CONF_REGISTER_SET,
    CUSTOM_MODEL,
    DEFAULT_ENTITY_PREFIX,
    DEVICE_PRESETS,
    DOMAIN,
    REGISTER_SET_DEFAULT,
)
from .constants.overrides import REGISTER_OVERRIDES
from .helpers.connection import (
    connection_in_use,
    connection_unique_id as _connection_unique_id,
    effective_connection,
    normalize_connection as _normalize_connection,
)

_LOGGER = logging.getLogger("helios_vallox.config_flow")


def _connection_schema() -> vol.Schema:
    """Return the unified connection schema."""
    return vol.Schema(
        {
            vol.Required(CONF_CONNECTION): SerialPortSelector(),
        }
    )


async def _async_can_connect(
    hass: HomeAssistant,
    connection: str,
) -> bool:
    """Check whether the configured transport can be opened."""
    helios = HeliosBase(connection=connection)

    try:
        return await hass.async_add_executor_job(helios._connect)

    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Connection test failed: %s", err)
        return False

    finally:
        try:
            await hass.async_add_executor_job(helios._disconnect)
        except Exception:  # noqa: BLE001
            pass


def _normalize_entity_prefix(value: str | None) -> str:
    """Normalize the user-visible entity prefix."""
    return str(value or "").strip()


def _build_entity_prefix_slug(value: str | None) -> str:
    """Build a slug from the user-visible entity prefix."""
    return slugify(_normalize_entity_prefix(value))


def _get_saved_entity_prefix(entry: config_entries.ConfigEntry) -> str:
    """Return the saved entity prefix from options or data."""
    return _normalize_entity_prefix(
        entry.options.get(
            CONF_ENTITY_PREFIX,
            entry.data.get(CONF_ENTITY_PREFIX, DEFAULT_ENTITY_PREFIX),
        )
    )


def _is_entity_prefix_in_use(
    entries: list[config_entries.ConfigEntry],
    prefix: str,
) -> bool:
    """Check if the entity prefix is already used by another config entry."""
    candidate_slug = _build_entity_prefix_slug(prefix)

    if not candidate_slug:
        return False

    for entry in entries:
        existing_prefix = _get_saved_entity_prefix(entry)
        if _build_entity_prefix_slug(existing_prefix) == candidate_slug:
            return True

    return False


def _parse_csv_values(value: str) -> list[int]:
    """Parse comma-separated integer values."""
    parts = [v.strip() for v in str(value or "").split(",") if v.strip()]
    return [int(v) for v in parts]


def _normalize_csv_without_off(value: str) -> str:
    """Normalize user input for fan speeds 1-8."""
    return ",".join(v.strip() for v in str(value or "").split(",") if v.strip())


def _csv_without_off(value: str | None) -> str:
    """Show fan speeds 1-8 in the UI, without internal speed 0."""
    parts = [v.strip() for v in str(value or "").split(",") if v.strip()]

    if len(parts) == 9 and parts[0] == "0":
        parts = parts[1:]

    return ",".join(parts)


def _validate_mode_csv(
    errors: dict[str, str],
    field: str,
    value: str,
) -> None:
    """Validate a comma-separated list of exactly 8 integer values."""
    if not str(value or "").strip():
        errors[field] = "invalid_csv_count"
        return

    parts = [v.strip() for v in str(value or "").split(",") if v.strip()]

    if len(parts) != 8:
        errors[field] = "invalid_csv_count"
        return

    try:
        [int(v) for v in parts]
    except ValueError:
        errors[field] = "invalid_csv_values"


def _normalize_mode_csv_with_off(value: str) -> str:
    """Normalize user input and prepend internal fan speed 0."""
    return "0," + _normalize_csv_without_off(value)


def _general_schema(values, *, include_entity_prefix=False) -> vol.Schema:
    """General settings shared by initial setup and the options flow."""
    model = values.get(CONF_DEVICE_MODEL, CUSTOM_MODEL)
    model_options = list(DEVICE_PRESETS)
    # Keep a previously saved model available if a preset is renamed/removed.
    if model not in model_options:
        model_options.append(model)

    schema = {}
    if include_entity_prefix:
        schema[
            vol.Required(
                CONF_ENTITY_PREFIX,
                default=values.get(CONF_ENTITY_PREFIX, DEFAULT_ENTITY_PREFIX),
            )
        ] = str

    schema.update(
        {
            vol.Required(
                CONF_DEVICE_MODEL,
                default=model,
            ): SelectSelector(
                SelectSelectorConfig(
                    options=model_options,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Required(
                CONF_REGISTER_SET,
                default=values.get(CONF_REGISTER_SET, REGISTER_SET_DEFAULT),
            ): SelectSelector(
                SelectSelectorConfig(
                    options=list(REGISTER_OVERRIDES),
                    translation_key=CONF_REGISTER_SET,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            ),
        }
    )
    return vol.Schema(schema)


def _house_schema(values) -> vol.Schema:
    """House parameters shared by initial setup and the options flow."""
    return vol.Schema(
        {
            vol.Required(
                CONF_HOUSE_AREA,
                default=values.get(CONF_HOUSE_AREA, 0),
            ): vol.Coerce(float),
            vol.Required(
                CONF_HOUSE_VOLUME,
                default=values.get(CONF_HOUSE_VOLUME, 0),
            ): vol.Coerce(float),
            vol.Required(
                CONF_ISOLATION_FACTOR,
                default=values.get(CONF_ISOLATION_FACTOR, 0.3),
            ): vol.Coerce(float),
        }
    )


def _details_schema(values) -> vol.Schema:
    """Editable technical characteristics, shown without internal speed 0."""
    return vol.Schema(
        {
            vol.Required(
                CONF_AIRFLOW_PER_MODE,
                default=_csv_without_off(values.get(CONF_AIRFLOW_PER_MODE, "")),
            ): str,
            vol.Required(
                CONF_POWER_PER_MODE,
                default=_csv_without_off(values.get(CONF_POWER_PER_MODE, "")),
            ): str,
            vol.Required(
                CONF_AC_MOTORS,
                default=values.get(CONF_AC_MOTORS, False),
            ): bool,
            vol.Required(
                CONF_HEATING_POWER,
                default=values.get(CONF_HEATING_POWER, 0),
            ): vol.Coerce(int),
        }
    )


def _validated_details(user_input, errors):
    """Validate fan tables and recalculate internal values identically in both flows."""
    airflow = user_input.get(CONF_AIRFLOW_PER_MODE, "")
    power = user_input.get(CONF_POWER_PER_MODE, "")
    _validate_mode_csv(errors, CONF_AIRFLOW_PER_MODE, airflow)
    _validate_mode_csv(errors, CONF_POWER_PER_MODE, power)
    if errors:
        return None

    details = dict(user_input)
    details[CONF_AIRFLOW_PER_MODE] = _normalize_mode_csv_with_off(airflow)
    details[CONF_POWER_PER_MODE] = _normalize_mode_csv_with_off(power)
    details[CONF_MAX_AIRFLOW] = max(_parse_csv_values(details[CONF_AIRFLOW_PER_MODE]))
    details[CONF_MAX_POWER] = max(_parse_csv_values(details[CONF_POWER_PER_MODE]))
    return details


class HeliosValloxConfigFlow(
    config_entries.ConfigFlow,
    domain=DOMAIN,
):
    """Config flow for Helios/Vallox ventilation."""

    VERSION = 2
    MINOR_VERSION = 2

    def __init__(self):
        self._data = {}

    @staticmethod
    @callback
    def async_get_options_flow(
        _config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Create the options flow."""
        return HeliosValloxOptionsFlowHandler()

    async def async_step_user(self, user_input=None):
        """Step 1: Select or enter the connection."""
        errors = {}

        if user_input is not None:
            connection = str(user_input.get(CONF_CONNECTION) or "").strip()

            if not connection:
                errors[CONF_CONNECTION] = "connection_required"
            else:
                try:
                    connection = _normalize_connection(connection)
                except ValueError:
                    errors[CONF_CONNECTION] = "invalid_connection"
                else:
                    entries = self.hass.config_entries.async_entries(DOMAIN)
                    if connection_in_use(entries, connection):
                        return self.async_abort(reason="already_configured")

                    if await _async_can_connect(self.hass, connection):
                        await self.async_set_unique_id(
                            _connection_unique_id(connection),
                            raise_on_progress=False,
                        )
                        self._abort_if_unique_id_configured()
                        if connection_in_use(
                            self.hass.config_entries.async_entries(DOMAIN),
                            connection,
                        ):
                            return self.async_abort(reason="already_configured")

                        self._data[CONF_CONNECTION] = connection
                        return await self.async_step_model()

                    errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                _connection_schema(), user_input or {}
            ),
            errors=errors,
            last_step=False,
        )

    async def async_step_model(self, user_input=None):
        """Step 2: Device name, model and register profile."""
        if CONF_CONNECTION not in self._data:
            return await self.async_step_user()

        errors = {}
        if user_input is not None:
            entity_prefix = _normalize_entity_prefix(
                user_input.get(CONF_ENTITY_PREFIX, DEFAULT_ENTITY_PREFIX)
            )
            if not entity_prefix or not _build_entity_prefix_slug(entity_prefix):
                errors["base"] = "invalid_entity_prefix"
            elif _is_entity_prefix_in_use(
                self.hass.config_entries.async_entries(DOMAIN), entity_prefix
            ):
                errors["base"] = "entity_prefix_in_use"
            else:
                if self._data.get(CONF_DEVICE_MODEL) != user_input[CONF_DEVICE_MODEL]:
                    for key in (
                        CONF_AIRFLOW_PER_MODE,
                        CONF_POWER_PER_MODE,
                        CONF_AC_MOTORS,
                        CONF_HEATING_POWER,
                        CONF_MAX_AIRFLOW,
                        CONF_MAX_POWER,
                    ):
                        self._data.pop(key, None)
                self._data.update(user_input)
                self._data[CONF_ENTITY_PREFIX] = entity_prefix
                return await self.async_step_details()

        return self.async_show_form(
            step_id="model",
            data_schema=_general_schema(
                {**self._data, **(user_input or {})}, include_entity_prefix=True
            ),
            errors=errors,
            last_step=False,
        )

    async def async_step_details(self, user_input=None):
        """Step 3: Technical characteristics of the selected model."""
        if CONF_DEVICE_MODEL not in self._data:
            return await self.async_step_model()

        model = self._data[CONF_DEVICE_MODEL]
        preset = DEVICE_PRESETS.get(model, DEVICE_PRESETS[CUSTOM_MODEL])
        errors = {}
        if user_input is not None:
            details = _validated_details(user_input, errors)
            if details is not None:
                self._data.update(details)
                return await self.async_step_house()

        return self.async_show_form(
            step_id="details",
            data_schema=_details_schema({**preset, **self._data, **(user_input or {})}),
            description_placeholders={"model": model},
            errors=errors,
            last_step=False,
        )

    async def async_step_house(self, user_input=None):
        """Step 4: House parameters used for ventilation calculations."""
        if CONF_MAX_AIRFLOW not in self._data:
            return await self.async_step_details()

        if user_input is not None:
            self._data.update(user_input)
            # The wizard can stay open while a second instance is set up.
            entries = self.hass.config_entries.async_entries(DOMAIN)
            if connection_in_use(entries, self._data[CONF_CONNECTION]):
                return self.async_abort(reason="already_configured")
            if _is_entity_prefix_in_use(entries, self._data[CONF_ENTITY_PREFIX]):
                return await self.async_step_model(self._data)

            return self.async_create_entry(
                title=self._data[CONF_ENTITY_PREFIX],
                data=self._data,
            )

        return self.async_show_form(
            step_id="house",
            data_schema=_house_schema(self._data),
            last_step=True,
        )

    async def async_step_reconfigure(self, user_input=None):
        """Change only the transport, keeping the existing device and options."""
        entry = self._get_reconfigure_entry()
        current_connection = effective_connection(entry.data, entry.options)
        errors = {}

        if user_input is not None:
            connection = str(user_input.get(CONF_CONNECTION) or "").strip()
            if not connection:
                errors[CONF_CONNECTION] = "connection_required"
            else:
                try:
                    connection = _normalize_connection(connection)
                except ValueError:
                    errors[CONF_CONNECTION] = "invalid_connection"
                else:
                    if connection_in_use(
                        self.hass.config_entries.async_entries(DOMAIN),
                        connection,
                        exclude_entry_id=entry.entry_id,
                    ):
                        errors[CONF_CONNECTION] = "connection_in_use"
                    # A different target must open successfully. The current
                    # target may be in use by polling, so do not open it twice.
                    elif connection == current_connection or await _async_can_connect(
                        self.hass, connection
                    ):
                        if connection_in_use(
                            self.hass.config_entries.async_entries(DOMAIN),
                            connection,
                            exclude_entry_id=entry.entry_id,
                        ):
                            errors[CONF_CONNECTION] = "connection_in_use"
                        else:
                            data = dict(entry.data)
                            options = dict(entry.options)
                            for store in (data, options):
                                for key in (CONF_CONNECTION, "ip_address", "port"):
                                    store.pop(key, None)
                            data[CONF_CONNECTION] = connection
                            return self.async_update_reload_and_abort(
                                entry,
                                unique_id=_connection_unique_id(connection),
                                data=data,
                                options=options,
                            )
                    else:
                        errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                _connection_schema(),
                user_input
                if user_input is not None
                else {
                    CONF_CONNECTION: current_connection or "",
                },
            ),
            errors=errors,
            last_step=True,
        )


class HeliosValloxOptionsFlowHandler(config_entries.OptionsFlowWithReload):
    """Edit device and house settings, without opening the bus connection."""

    def __init__(self) -> None:
        self._pending_general = None
        self._pending_details = None

    async def async_step_init(self, user_input=None):
        """Step 1: General device and register settings."""
        if user_input is not None:
            self._pending_general = dict(user_input)
            return await self.async_step_details()

        values = {**self.config_entry.data, **self.config_entry.options}
        if values.get(CONF_REGISTER_SET) not in REGISTER_OVERRIDES:
            values[CONF_REGISTER_SET] = REGISTER_SET_DEFAULT

        return self.async_show_form(
            step_id="init",
            data_schema=_general_schema(values),
            last_step=False,
        )

    async def async_step_details(self, user_input=None):
        """Step 2: Edit the chosen model's technical characteristics."""
        if self._pending_general is None:
            return await self.async_step_init()

        current = {**self.config_entry.data, **self.config_entry.options}
        model = self._pending_general[CONF_DEVICE_MODEL]
        previous_model = current.get(CONF_DEVICE_MODEL, CUSTOM_MODEL)
        # Only a deliberate change to a named preset replaces the current
        # characteristics. A switch to Custom preserves the user's values.
        if model != previous_model and model != CUSTOM_MODEL:
            values = DEVICE_PRESETS.get(model, current)
        else:
            values = current

        errors = {}
        if user_input is not None:
            details = _validated_details(user_input, errors)
            if details is not None:
                self._pending_details = details
                return await self.async_step_house()

        return self.async_show_form(
            step_id="details",
            data_schema=_details_schema({**values, **(user_input or {})}),
            description_placeholders={"model": model},
            errors=errors,
            last_step=False,
        )

    async def async_step_house(self, user_input=None):
        """Step 3: Edit house parameters independently of the selected model."""
        if self._pending_details is None:
            return await self.async_step_details()

        if user_input is not None:
            options = {
                **self.config_entry.options,
                **self._pending_general,
                **self._pending_details,
                **user_input,
            }
            return self.async_create_entry(title="", data=options)

        current = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="house",
            data_schema=_house_schema(current),
            last_step=True,
        )
