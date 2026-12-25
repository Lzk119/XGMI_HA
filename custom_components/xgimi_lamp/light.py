"""Lamp entity."""
from __future__ import annotations

from homeassistant.components.light import (ATTR_BRIGHTNESS, ATTR_COLOR_TEMP_KELVIN,
                                          ATTR_EFFECT, ColorMode, LightEntity,
                                          LightEntityFeature)
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (CT_MAX_KELVIN, CT_MAX_VALUE, CT_MIN_KELVIN, CT_MIN_VALUE,
                    DOMAIN, MODES, MODE_BY_NAME)


def _value_to_kelvin(value: int) -> int:
    ratio = (value - CT_MIN_VALUE) / (CT_MAX_VALUE - CT_MIN_VALUE)
    return int(CT_MIN_KELVIN + ratio * (CT_MAX_KELVIN - CT_MIN_KELVIN))


def _kelvin_to_value(kelvin: int) -> int:
    ratio = (kelvin - CT_MIN_KELVIN) / (CT_MAX_KELVIN - CT_MIN_KELVIN)
    value = CT_MIN_VALUE + ratio * (CT_MAX_VALUE - CT_MIN_VALUE)
    return max(CT_MIN_VALUE, min(CT_MAX_VALUE, round(value)))


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([XgimiLamp(coordinator, entry)])


class XgimiLamp(CoordinatorEntity, LightEntity):
    _attr_has_entity_name = True
    _attr_name = "灯光"
    _attr_color_mode = ColorMode.COLOR_TEMP
    _attr_supported_color_modes = {ColorMode.COLOR_TEMP}
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_effect_list = list(MODES.values())
    _attr_min_color_temp_kelvin = CT_MIN_KELVIN
    _attr_max_color_temp_kelvin = CT_MAX_KELVIN

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.data['sn']}_lamp"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.data["sn"])},
            "name": "极米神灯",
            "manufacturer": "XGIMI",
            "model": "CP01",
        }

    @property
    def _data(self):
        return self.coordinator.data or {}

    @property
    def available(self):
        return super().available and bool(self._data.get("isOnline", True))

    @property
    def is_on(self):
        return self._data.get("openStatus") == 1

    @property
    def brightness(self):
        value = self._data.get("brightness") or 0
        return round(value / 100 * 255) if value else None

    @property
    def color_temp_kelvin(self):
        value = self._data.get("colorTemperature")
        return _value_to_kelvin(value) if value else None

    @property
    def effect(self):
        return MODES.get(self._data.get("mode"))

    def _optimistic(self, **changes):
        data = dict(self.coordinator.data or {})
        data.update(changes)
        self.coordinator.async_set_updated_data(data)

    async def async_turn_on(self, **kwargs):
        client, sn = self.coordinator.client, self.coordinator.sn
        changes = {"openStatus": 1}
        if ATTR_BRIGHTNESS in kwargs:
            changes["brightness"] = max(1, round(kwargs[ATTR_BRIGHTNESS] / 255 * 100))
        if ATTR_COLOR_TEMP_KELVIN in kwargs:
            changes["colorTemperature"] = _kelvin_to_value(kwargs[ATTR_COLOR_TEMP_KELVIN])
        if ATTR_EFFECT in kwargs and kwargs[ATTR_EFFECT] in MODE_BY_NAME:
            changes["mode"] = MODE_BY_NAME[kwargs[ATTR_EFFECT]]
        self._optimistic(**changes)
        if ATTR_EFFECT in kwargs and kwargs[ATTR_EFFECT] in MODE_BY_NAME:
            await client.set_lamp_mode(sn, MODE_BY_NAME[kwargs[ATTR_EFFECT]])
        if not self.is_on:
            await client.set_lamp_onoff(sn, True)
        if ATTR_BRIGHTNESS in kwargs:
            await client.set_lamp_brightness(
                sn, max(1, round(kwargs[ATTR_BRIGHTNESS] / 255 * 100)))
        if ATTR_COLOR_TEMP_KELVIN in kwargs:
            await client.set_lamp_color_temp(
                sn, _kelvin_to_value(kwargs[ATTR_COLOR_TEMP_KELVIN]))
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs):
        self._optimistic(openStatus=0)
        await self.coordinator.client.set_lamp_onoff(self.coordinator.sn, False)
        await self.coordinator.async_request_refresh()
