"""Tripaton: vozila, kilometri, potrošnja i troškovi u Home Assistantu."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_TOKEN, CONF_URL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TroskoviClient
from .const import SERVER_URL
from .coordinator import TroskoviCoordinator

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.DEVICE_TRACKER]

type TroskoviConfigEntry = ConfigEntry[TroskoviCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: TroskoviConfigEntry) -> bool:
    # Unos iz verzije prije 0.13.0 s drugom adresom servera: njegov token ne smije otići na tripaton.com.
    if (entry.data.get(CONF_URL) or SERVER_URL).rstrip("/") != SERVER_URL:
        raise ConfigEntryAuthFailed("Token je izdan za drugu adresu servera")
    client = TroskoviClient(async_get_clientsession(hass), SERVER_URL, entry.data[CONF_API_TOKEN])
    coordinator = TroskoviCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TroskoviConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload(hass: HomeAssistant, entry: TroskoviConfigEntry) -> None:
    """Promjena opcija (interval osvježavanja, slanje lokacije doma)."""
    await hass.config_entries.async_reload(entry.entry_id)
