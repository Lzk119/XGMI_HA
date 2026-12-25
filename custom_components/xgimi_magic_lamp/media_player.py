"""Projector entity: state from cloud tvStatus.
Control priority: WoL -> LAN key -> voice command (last resort, device speaks)."""
from __future__ import annotations

import asyncio

from homeassistant.components.media_player import (MediaPlayerEntity,
                                                   MediaPlayerEntityFeature,
                                                   MediaPlayerState)
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import send_lan_key, send_tcp_key, send_voice_command, send_wol
from .const import CONF_IP, CONF_MAC, CONF_VOICE_DELAY, CONF_VOICE_FALLBACK, DOMAIN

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
    )

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._ip = entry.data.get(CONF_IP, "")
        self._voice_fallback = entry.options.get(CONF_VOICE_FALLBACK, False)
        self._voice_delay = entry.options.get(CONF_VOICE_DELAY, 40)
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

    async def _tv_on(self) -> bool:
        await self.coordinator.async_request_refresh()
        return (self.coordinator.data or {}).get("tvStatus") == 1

    async def async_turn_on(self):
        if not self._ip:
            return
        # TCP power key wakes the projector silently, takes ~30s
        try:
            await self.hass.async_add_executor_job(
                send_tcp_key, self._ip, "power_on")
        except OSError:
            if self._mac:
                await self.hass.async_add_executor_job(
                    send_wol, self._ip, self._mac)
        waited = 0
        while waited < self._voice_delay:
            await asyncio.sleep(5)
            waited += 5
            if await self._tv_on():
                return
        if self._voice_fallback:
            # last resort: voice command channel (device replies out loud)
            await self.hass.async_add_executor_job(
                send_voice_command, self._ip, "打开投影仪")
            await asyncio.sleep(5)
            await self.coordinator.async_request_refresh()

    async def async_turn_off(self):
        if not self._ip:
            return
        try:
            await self.hass.async_add_executor_job(
                send_tcp_key, self._ip, "power_off_now")
        except OSError:
            await self.hass.async_add_executor_job(
                send_lan_key, self._ip, KEY_POWER)
        await asyncio.sleep(5)
        if self._voice_fallback and await self._tv_on():
            await self.hass.async_add_executor_job(
                send_voice_command, self._ip, "关闭投影仪")
            await asyncio.sleep(5)
            await self.coordinator.async_request_refresh()

    async def async_volume_up(self):
        if self._ip:
            await self.hass.async_add_executor_job(
                send_tcp_key, self._ip, "volume_up")

    async def async_volume_down(self):
        if self._ip:
            await self.hass.async_add_executor_job(
                send_tcp_key, self._ip, "volume_down")

