"""Config flow: SMS login + device info. Reauth on token expiry."""
from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import XgimiApiError, XgimiClient
from .const import (CONF_ACCESS_TOKEN, CONF_IP, CONF_MAC, CONF_MOBILE,
                    CONF_OPEN_ID, CONF_POLL_INTERVAL, CONF_REFRESH_TOKEN, CONF_SN,
                    CONF_TOKEN,
                    CONF_VOICE_DELAY, CONF_VOICE_FALLBACK, DOMAIN)


class XgimiConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry):
        return XgimiOptionsFlow(config_entry)

    def __init__(self):
        self._mobile = None
        self._client = None

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            self._mobile = user_input[CONF_MOBILE]
            self._client = XgimiClient(async_get_clientsession(self.hass))
            try:
                await self._client.send_sms(self._mobile)
            except Exception:
                errors["base"] = "sms_failed"
            else:
                return await self.async_step_code()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_MOBILE): str}),
            errors=errors,
        )

    async def async_step_code(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                await self._client.login_sms(self._mobile, user_input["code"])
            except Exception:
                errors["base"] = "login_failed"
            else:
                sn = user_input[CONF_SN].strip()
                await self.async_set_unique_id(sn)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"极米神灯 {sn}",
                    data={
                        CONF_MOBILE: self._mobile,
                        CONF_SN: sn,
                        CONF_IP: user_input.get(CONF_IP, ""),
                        CONF_MAC: user_input.get(CONF_MAC, ""),
                        CONF_OPEN_ID: self._client.open_id,
                        CONF_TOKEN: self._client.token,
                        CONF_ACCESS_TOKEN: self._client.access_token,
                        CONF_REFRESH_TOKEN: self._client.refresh_token,
                    },
                )
        return self.async_show_form(
            step_id="code",
            data_schema=vol.Schema({
                vol.Required("code"): str,
                vol.Required(CONF_SN): str,
                vol.Required(CONF_IP): str,
                vol.Optional(CONF_MAC, default=""): str,
            }),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data):
        self._mobile = entry_data.get(CONF_MOBILE)
        self._client = XgimiClient(async_get_clientsession(self.hass))
        try:
            await self._client.send_sms(self._mobile)
        except Exception:
            pass
        return await self.async_step_reauth_code()

    async def async_step_reauth_code(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                await self._client.login_sms(self._mobile, user_input["code"])
            except Exception:
                errors["base"] = "login_failed"
            else:
                entry = self._get_reauth_entry()
                self.hass.config_entries.async_update_entry(
                    entry,
                    data={
                        **entry.data,
                        CONF_OPEN_ID: self._client.open_id,
                        CONF_TOKEN: self._client.token,
                        CONF_ACCESS_TOKEN: self._client.access_token,
                        CONF_REFRESH_TOKEN: self._client.refresh_token,
                    },
                )
                await self.hass.config_entries.async_reload(entry.entry_id)
                return self.async_abort(reason="reauth_successful")
        return self.async_show_form(
            step_id="reauth_code",
            data_schema=vol.Schema({vol.Required("code"): str}),
            errors=errors,
        )



class XgimiOptionsFlow(config_entries.OptionsFlow):
    def __init__(self, config_entry):
        self._entry = config_entry

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        options = self._entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required(CONF_VOICE_FALLBACK,
                             default=options.get(CONF_VOICE_FALLBACK, False)): bool,
                vol.Required(CONF_POLL_INTERVAL,
                             default=options.get(CONF_POLL_INTERVAL, 30)):
                    vol.All(vol.Coerce(int), vol.Range(min=1, max=3600)),
                vol.Required(CONF_VOICE_DELAY,
                             default=options.get(CONF_VOICE_DELAY, 40)):
                    vol.All(vol.Coerce(int), vol.Range(min=5, max=300)),
            }),
        )
