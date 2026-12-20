"""Dijagnostika (bez tokena)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_TOKEN
from homeassistant.core import HomeAssistant

from . import TroskoviConfigEntry


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: TroskoviConfigEntry) -> dict[str, Any]:
    return {
        "entry": async_redact_data(entry.as_dict(), {CONF_API_TOKEN}),
        "data": entry.runtime_data.data,
    }
