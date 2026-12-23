"""Klijent za API Troškova putovanja (samo čitanje)."""

from __future__ import annotations

from typing import Any

import aiohttp


class TroskoviApiError(Exception):
    """Server nije dostupan ili je vratio grešku."""


class TroskoviAuthError(TroskoviApiError):
    """Token nije valjan ili je opozvan."""


class TroskoviPlanError(TroskoviApiError):
    """Paket računa ne uključuje Home Assistant (HTTP 402)."""


class TroskoviClient:
    """Dohvaća podatke svih vozila korisnika jednim pozivom (GET /api/v1/ha/vehicles)."""

    def __init__(self, session: aiohttp.ClientSession, url: str, token: str) -> None:
        self._session = session
        self._url = url.rstrip("/")
        self._token = token

    @property
    def url(self) -> str:
        return self._url

    async def async_get_vehicles(self, home: tuple[float, float] | None = None) -> dict[str, Any]:
        """home: koordinate doma za najjeftiniju postaju (zaokružene na oko 100 m)."""
        params = {"lat": f"{home[0]:.3f}", "lng": f"{home[1]:.3f}"} if home else None
        try:
            async with self._session.get(
                f"{self._url}/api/v1/ha/vehicles",
                params=params,
                headers={"Authorization": f"Bearer {self._token}", "Accept": "application/json"},
                timeout=aiohttp.ClientTimeout(total=20),
                # API ne preusmjerava: token i koordinate doma ne smiju otići na drugu adresu.
                allow_redirects=False,
            ) as resp:
                if resp.status in (401, 403):
                    raise TroskoviAuthError(f"HTTP {resp.status}")
                if resp.status == 402:
                    raise TroskoviPlanError("HTTP 402")
                if resp.status != 200:
                    raise TroskoviApiError(f"HTTP {resp.status}")
                payload = await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise TroskoviApiError(str(err) or err.__class__.__name__) from err
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict) or not isinstance(data.get("user"), dict) or not isinstance(data.get("vehicles"), list):
            raise TroskoviApiError("Neočekivan odgovor servera")
        return data
