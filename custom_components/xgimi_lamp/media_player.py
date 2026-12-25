"""Projector entity: state from cloud tvStatus, control via LAN keys / WoL."""
from __future__ import annotations

from homeassistant.components.media_player import (MediaPlayerEntity,
                                                   MediaPlayerEntityFeature,
                                                   MediaPlayerState)
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import send_lan_key, send_wol
from .const import CONF_IP, CONF_MAC, DOMAIN

KEY_POWER = 116
KEY_VOL_UP = 115
KEY_VOL_DOWN = 114
KEY_MUTE = 164


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([XgimiProjector(coordinator, entry)])


class XgimiProjector(CoordinatorEntity, MediaPlayerEntity):
    _attr_has_entity_name = True
    _attr_name = "投影仪"
    _attr_supported_features = (
        MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.VOLUME_MUTE
    )

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._ip = entry.data.get(CONF_IP, "")
        self._mac = entry.data.get(CONF_MAC, "")
        self._attr_unique_id = f"{entry.data['sn']}_projector"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.data["sn"])},
            "name": "极米神灯",
            "manufacturer": "XGIMI",
            "model": "CP01",
        }

    @property
    def state(self):
        data = self.coordinator.data or {}
        if not data.get("isOnline", True):
            return MediaPlayerState.OFF
        return (MediaPlayerState.ON if data.get("tvStatus") == 1
                else MediaPlayerState.OFF)

    async def async_turn_on(self):
        if self._mac and self._ip:
            await self.hass.async_add_executor_job(send_wol, self._ip, self._mac)
        if self._ip:
            await self.hass.async_add_executor_job(
                send_lan_key, self._ip, KEY_POWER)
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self):
        if self._ip:
            await self.hass.async_add_executor_job(
                send_lan_key, self._ip, KEY_POWER)
        await self.coordinator.async_request_refresh()

    async def async_volume_up(self):
        if self._ip:
            await self.hass.async_add_executor_job(
                send_lan_key, self._ip, KEY_VOL_UP)

    async def async_volume_down(self):
        if self._ip:
            await self.hass.async_add_executor_job(
                send_lan_key, self._ip, KEY_VOL_DOWN)

    async def async_mute_volume(self, mute):
        if self._ip:
            await self.hass.async_add_executor_job(
                send_lan_key, self._ip, KEY_MUTE)
