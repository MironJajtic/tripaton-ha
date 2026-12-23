"""Periodično osvježavanje podataka sa servera."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import TroskoviApiError, TroskoviAuthError, TroskoviClient, TroskoviPlanError
from .const import CONF_SCAN_INTERVAL, CONF_SEND_HOME, DEFAULT_SCAN_INTERVAL, DEFAULT_SEND_HOME, DOMAIN

_LOGGER = logging.getLogger(__name__)


class TroskoviCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Podaci: {"user": {...}, "vehicles": {id: vozilo}}."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: TroskoviClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(minutes=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)),
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            data = await self.client.async_get_vehicles(self._home())
        except TroskoviAuthError as err:
            raise ConfigEntryAuthFailed("Token nije valjan ili je opozvan") from err
        except TroskoviPlanError as err:
            raise UpdateFailed("Paket Tripaton računa ne uključuje Home Assistant") from err
        except TroskoviApiError as err:
            raise UpdateFailed(f"Server nije dostupan: {err}") from err
        return {"user": data.get("user", {}), "vehicles": {v["id"]: v for v in data.get("vehicles", [])}}

    def _home(self) -> tuple[float, float] | None:
        """Koordinate doma iz HA (ako ih korisnik nije isključio u opcijama)."""
        if not self.config_entry.options.get(CONF_SEND_HOME, DEFAULT_SEND_HOME):
            return None
        lat, lng = self.hass.config.latitude, self.hass.config.longitude
        return (lat, lng) if lat is not None and lng is not None else None
