"""Postavljanje integracije: API token (samo čitanje) za https://tripaton.com."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_API_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TroskoviApiError, TroskoviAuthError, TroskoviClient, TroskoviPlanError
from .const import CONF_SCAN_INTERVAL, CONF_SEND_HOME, DEFAULT_SCAN_INTERVAL, DEFAULT_SEND_HOME, DOMAIN, SERVER_URL

_LOGGER = logging.getLogger(__name__)

TOKEN_SCHEMA = vol.Schema({vol.Required(CONF_API_TOKEN): str})


async def _validate(hass: HomeAssistant, token: str) -> dict[str, Any]:
    """Vraća korisnika ako token radi."""
    data = await TroskoviClient(async_get_clientsession(hass), SERVER_URL, token.strip()).async_get_vehicles()
    if not data["user"].get("id"):
        raise TroskoviApiError("Odgovor bez računa")
    return data["user"]


def _errors_for(err: Exception) -> dict[str, str]:
    if isinstance(err, TroskoviAuthError):
        return {"base": "invalid_auth"}
    if isinstance(err, TroskoviPlanError):
        return {"base": "plan_required"}
    if isinstance(err, TroskoviApiError):
        return {"base": "cannot_connect"}
    _LOGGER.exception("Neočekivana greška pri provjeri")
    return {"base": "unknown"}


class TroskoviConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            token = user_input[CONF_API_TOKEN].strip()
            try:
                user = await _validate(self.hass, token)
            except Exception as err:  # noqa: BLE001
                errors = _errors_for(err)
            else:
                await self.async_set_unique_id(f"tripaton.com-{user['id']}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=user.get("name") or "Tripaton",
                    data={CONF_URL: SERVER_URL, CONF_API_TOKEN: token},
                )
        return self.async_show_form(
            step_id="user",
            data_schema=TOKEN_SCHEMA,
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            token = user_input[CONF_API_TOKEN].strip()
            try:
                user = await _validate(self.hass, token)
            except Exception as err:  # noqa: BLE001
                errors = _errors_for(err)
            else:
                # Token drugog računa bi tuđe podatke upisao u postojeće entitete i povijest.
                # Uspoređuje se samo ID računa: stariji unosi imaju drugu adresu ispred njega.
                if entry.unique_id and entry.unique_id.rsplit("-", 1)[-1] != str(user["id"]):
                    return self.async_abort(reason="wrong_account")
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_URL: SERVER_URL, CONF_API_TOKEN: token}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=TOKEN_SCHEMA,
            errors=errors,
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
