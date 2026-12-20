"""Postavljanje integracije: adresa servera i API token (samo čitanje)."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any
from urllib.parse import urlparse

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_API_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TroskoviApiError, TroskoviAuthError, TroskoviClient
from .const import CONF_SCAN_INTERVAL, CONF_SEND_HOME, DEFAULT_SCAN_INTERVAL, DEFAULT_SEND_HOME, DOMAIN

_LOGGER = logging.getLogger(__name__)

DEFAULT_URL = "https://tripaton.com"
USER_SCHEMA = vol.Schema({vol.Required(CONF_URL, default=DEFAULT_URL): str, vol.Required(CONF_API_TOKEN): str})
REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_API_TOKEN): str})


def _normalize(url: str) -> str:
    url = url.strip().split("#", 1)[0].rstrip("/")
    # Česta greška: zalijepljena adresa API-ja (…/api/v1) umjesto adrese servera.
    for suffix in ("/api/v1", "/api"):
        if url.endswith(suffix):
            url = url[: -len(suffix)]
    if not urlparse(url).scheme:
        url = f"https://{url}"
    return url


async def _validate(hass: HomeAssistant, url: str, token: str) -> dict[str, Any]:
    """Vraća korisnika ako server i token rade."""
    data = await TroskoviClient(async_get_clientsession(hass), url, token.strip()).async_get_vehicles()
    return data.get("user", {})


def _errors_for(err: Exception) -> dict[str, str]:
    if isinstance(err, TroskoviAuthError):
        return {"base": "invalid_auth"}
    if isinstance(err, TroskoviApiError):
        return {"base": "cannot_connect"}
    _LOGGER.exception("Neočekivana greška pri provjeri")
    return {"base": "unknown"}


class TroskoviConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            url = _normalize(user_input[CONF_URL])
            token = user_input[CONF_API_TOKEN].strip()
            try:
                user = await _validate(self.hass, url, token)
            except Exception as err:  # noqa: BLE001
                errors = _errors_for(err)
            else:
                await self.async_set_unique_id(f"{urlparse(url).netloc}-{user.get('id')}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=user.get("name") or urlparse(url).netloc,
                    data={CONF_URL: url, CONF_API_TOKEN: token},
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            errors=errors,
            description_placeholders={"default_url": DEFAULT_URL},
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            token = user_input[CONF_API_TOKEN].strip()
            try:
                await _validate(self.hass, entry.data[CONF_URL], token)
            except Exception as err:  # noqa: BLE001
                errors = _errors_for(err)
            else:
                return self.async_update_reload_and_abort(entry, data_updates={CONF_API_TOKEN: token})
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=REAUTH_SCHEMA,
            errors=errors,
            description_placeholders={"url": entry.data[CONF_URL]},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        return TroskoviOptionsFlow()


class TroskoviOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        opts = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SCAN_INTERVAL, default=opts.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)): vol.All(
                        vol.Coerce(int), vol.Range(min=1, max=60)
                    ),
                    vol.Required(CONF_SEND_HOME, default=opts.get(CONF_SEND_HOME, DEFAULT_SEND_HOME)): bool,
                }
            ),
        )
