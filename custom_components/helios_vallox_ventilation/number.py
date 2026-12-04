import logging
from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .device_info import build_device_info, build_entity_id, get_fan_type
from .constants import (
    DC_ONLY_NUMBER_KEYS,
    DOMAIN,
    FAN_TYPE_AC,
    NUMBER_ENTITIES,
    UI_NUMBER_ENTITIES,
    RH_NUMBER_KEYS,
    CO2_NUMBER_KEYS,
    SOFTBOOST_NUMBER_ENTITIES,
)


_LOGGER = logging.getLogger("helios_vallox.number")


def _should_create_number(coordinator, key: str) -> bool:
    """Return True if this number should be exposed as HA entity."""
    if key in RH_NUMBER_KEYS:
        return coordinator.has_capability("rh")
    if key in CO2_NUMBER_KEYS:
        return coordinator.has_capability("co2")
    return True


def apply_fan_type_change_visibility(
    hass: HomeAssistant, entry_id: str, new_fan_type: str
) -> None:
    """On a fan type change, hide (AC) or unhide (DC) the DC voltage settings.

    Called only when the user changes the fan type, so a later manual
    hide/unhide survives restarts. Unhiding only reverts this integration's
    own hiding. Registry entries (IDs, history) are never removed. New entities
    of an AC entry start hidden via entity_registry_visible_default.
    """
    is_ac = new_fan_type == FAN_TYPE_AC
    registry = er.async_get(hass)
    for key in DC_ONLY_NUMBER_KEYS:
        entity_id = registry.async_get_entity_id(
            "number", DOMAIN, f"{entry_id}_{key}"
        )
        if entity_id is None:
            continue
        reg_entry = registry.async_get(entity_id)
        if is_ac and reg_entry.hidden_by is None:
            registry.async_update_entity(
                entity_id, hidden_by=er.RegistryEntryHider.INTEGRATION
            )
        elif not is_ac and reg_entry.hidden_by is er.RegistryEntryHider.INTEGRATION:
            registry.async_update_entity(entity_id, hidden_by=None)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:

    coordinator = hass.data[DOMAIN][entry.entry_id]

    entities = [
        HeliosNumber(coordinator, entry, number_def)
        for number_def in NUMBER_ENTITIES
        if _should_create_number(coordinator, number_def["key"])
    ]

    # Global UI/helper number entities. These are global dashboard state entities
    # and are not meant to be assigned to a specific ventilation device.
    for number_def in UI_NUMBER_ENTITIES:
        storage_key = number_def["storage_key"]
        existing_entity = hass.data[DOMAIN].get(storage_key)
        if existing_entity is None or getattr(existing_entity, "platform", None) is None:
            entity = Helios_Vallox_Ui_Numbers(number_def)
            hass.data[DOMAIN][storage_key] = entity
            entities.append(entity)

    # Per-device soft-boost settings.
    # These do not write directly to the ventilation unit.
    entities.extend(
        HeliosSoftBoostNumber(coordinator, entry, number_def)
        for number_def in SOFTBOOST_NUMBER_ENTITIES
    )

    async_add_entities(entities)


class HeliosNumber(CoordinatorEntity, NumberEntity):

    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, number_def):
        super().__init__(coordinator.coordinator)
        self._coordinator = coordinator
        self._variable = number_def["key"]
        self._attr_translation_key = number_def["key"]
        self._attr_unique_id = f"{entry.entry_id}_{number_def['key']}"
        self.entity_id = build_entity_id("number", entry, number_def["key"])
        self._attr_native_unit_of_measurement = number_def.get("unit")
        self._attr_native_min_value = number_def.get("min", 0)
        self._attr_native_max_value = number_def.get("max", 255)
        self._attr_native_step = number_def.get("step", 1)
        self._attr_icon = number_def.get("icon")
        self._attr_mode = NumberMode.SLIDER if number_def.get("mode") == "slider" else NumberMode.BOX
        self._attr_entity_registry_enabled_default = number_def.get("enabled_default", True)
        self._description = number_def.get("description")
        if number_def["key"] in DC_ONLY_NUMBER_KEYS and get_fan_type(entry) == FAN_TYPE_AC:
            # New registry entries; existing: apply_fan_type_change_visibility
            self._attr_entity_registry_visible_default = False
            self._description = f"{self._description} (DC fans only; no effect on this AC unit)"
        self._factory_setting = number_def.get("factory_setting")
        entity_category = number_def.get("entity_category")
        if entity_category:
            self._attr_entity_category = EntityCategory(entity_category)
        self._entry = entry

    async def async_set_native_value(self, value: float) -> None:
        int_value = int(value)
        await self.hass.async_add_executor_job(
            self._coordinator.write_value,
            self._variable,
            int_value,
            self._attr_native_min_value,
            self._attr_native_max_value,
        )
        self.async_write_ha_state()

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information."""
        return build_device_info(self._entry)

    @property
    def native_value(self):
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.get(self._variable)

    @property
    def extra_state_attributes(self):
        attrs = {}
        if self._factory_setting is not None:
            attrs["factory_setting"] = self._factory_setting
        if self._description:
            attrs["description"] = self._description
        return attrs if attrs else None


class HeliosSoftBoostNumber(RestoreEntity, NumberEntity):
    """Local per-device Softboost setting without direct bus access."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator, entry: ConfigEntry, number_def: dict) -> None:
        self._coordinator = coordinator
        self._entry = entry
        self._variable = number_def["key"]

        self._attr_translation_key = self._variable
        self._attr_unique_id = f"{entry.entry_id}_{self._variable}"
        self.entity_id = build_entity_id("number", entry, self._variable)

        self._attr_native_unit_of_measurement = number_def.get("unit")
        self._attr_native_min_value = number_def["min"]
        self._attr_native_max_value = number_def["max"]
        self._attr_native_step = number_def["step"]
        self._attr_icon = number_def.get("icon")
        self._attr_mode = (
            NumberMode.SLIDER
            if number_def.get("mode") == "slider"
            else NumberMode.BOX
        )

        self._default_value = number_def["initial"]
        self._attr_native_value = self._default_value

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information."""
        return build_device_info(self._entry)

    async def async_added_to_hass(self) -> None:
        """Restore previous Softboost setting after HA restart."""
        await super().async_added_to_hass()

        last_state = await self.async_get_last_state()
        if last_state is not None:
            try:
                self._attr_native_value = self._normalize_value(last_state.state)
            except (TypeError, ValueError):
                self._attr_native_value = self._default_value

        self._sync_to_controller()

    async def async_set_native_value(self, value: float) -> None:
        """Store local Softboost setting without writing to the ventilation unit."""
        softboost = self._coordinator.softboost
        # Softboost settings are only editable before starting.
        # During an active run, the user must stop and restart with new settings.
        if softboost.is_active:
            _LOGGER.debug(
                "Ignoring change of %s while Softboost is active",
                self._variable,
            )
            self.async_write_ha_state()
            return
        self._attr_native_value = self._normalize_value(value)
        self._sync_to_controller()
        await softboost.async_save()
        self.async_write_ha_state()

    def _sync_to_controller(self) -> None:
        """Keep the Softboost controller in sync with the visible settings."""
        softboost = self._coordinator.softboost

        if self._variable == "softboost_level":
            softboost.state.level = int(self._attr_native_value)
            return

        if self._variable == "softboost_duration":
            softboost.state.duration_seconds = int(self._attr_native_value) * 60

    def _normalize_value(self, value) -> int:
        """Normalize and clamp value to the configured range."""
        int_value = int(float(value))
        return max(
            int(self._attr_native_min_value),
            min(int(self._attr_native_max_value), int_value),
        )


class Helios_Vallox_Ui_Numbers(RestoreEntity, NumberEntity):
    """Global UI/helper number entity without ventilation bus access."""

    _attr_has_entity_name = True

    _attr_should_poll = False
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(self, number_def: dict) -> None:

        self._storage_key = number_def["storage_key"]
        self._attr_name = number_def["name"]
        self._attr_unique_id = number_def["unique_id"]
        self._attr_suggested_object_id = number_def["object_id"]

        self._attr_native_min_value = number_def["min"]
        self._attr_native_max_value = number_def["max"]
        self._attr_native_step = number_def["step"]
        self._attr_icon = number_def.get("icon")

        self._default_value = number_def["initial"]
        self._attr_native_value = self._default_value

    @property
    def device_info(self) -> None:
        """Return no device information.
        This is a global UI/helper entity and must not be assigned
        to one specific ventilation device.
        """
        return None

    async def async_will_remove_from_hass(self) -> None:
        """Clear stored global UI/helper reference when the entity is removed."""
        domain_data = self.hass.data.get(DOMAIN)

        if domain_data is not None and domain_data.get(self._storage_key) is self:
            domain_data.pop(self._storage_key, None)

    async def async_added_to_hass(self) -> None:
        """Restore previous UI/helper value."""
        await super().async_added_to_hass()

        last_state = await self.async_get_last_state()
        if last_state is None:
            return

        try:
            self._attr_native_value = self._normalize_value(last_state.state)
        except (TypeError, ValueError):
            self._attr_native_value = self._default_value

    async def async_set_native_value(self, value: float) -> None:
        """Set local UI/helper value.
        This intentionally does not write anything to the ventilation unit.
        """
        self._attr_native_value = self._normalize_value(value)
        self.async_write_ha_state()

    def _normalize_value(self, value) -> int:
        """Normalize and clamp the value to the configured range."""
        int_value = int(float(value))

        return max(
            int(self._attr_native_min_value),
            min(int(self._attr_native_max_value), int_value),
        )