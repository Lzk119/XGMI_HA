"""XGIMI 神灯 CP01 integration."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import XgimiApiError, XgimiAuthError, XgimiClient
from .const import (CONF_ACCESS_TOKEN, CONF_OPEN_ID, CONF_POLL_INTERVAL,
                    CONF_REFRESH_TOKEN, CONF_SN, CONF_TOKEN, DOMAIN)

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.LIGHT, Platform.MEDIA_PLAYER]


class XgimiCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry, client: XgimiClient):
        super().__init__(hass, _LOGGER, name=DOMAIN,
                         update_interval=timedelta(seconds=entry.options.get(CONF_POLL_INTERVAL, 30)))
        self.entry = entry
        self.client = client
        self.sn = entry.data[CONF_SN]
        self._poll_count = 0

    async def _async_update_data(self):
        try:
            data = await self.client.get_light_info(self.sn)
        except XgimiAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except Exception as err:
            raise UpdateFailed(str(err)) from err
        # keepalive roughly every 6 hours to keep the session warm
        self._poll_count += 1
        interval = self.entry.options.get(CONF_POLL_INTERVAL, 30)
        if self._poll_count % max(1, 21600 // interval) == 0:
            try:
                await self.client.keepalive()
            except Exception:
                _LOGGER.debug("keepalive failed", exc_info=True)
        return data


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    client = XgimiClient(
        async_get_clientsession(hass),
        open_id=entry.data.get(CONF_OPEN_ID, ""),
        token=entry.data.get(CONF_TOKEN, ""),
        access_token=entry.data.get(CONF_ACCESS_TOKEN, ""),
        refresh_token=entry.data.get(CONF_REFRESH_TOKEN, ""),
    )
    coordinator = XgimiCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id)
        return True
    return False



async def _async_update_listener(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)
