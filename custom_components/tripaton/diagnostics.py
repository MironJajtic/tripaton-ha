"""Dijagnostika bez tokena i osobnih podataka (korisnici je lijepe u javne prijave grešaka)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import REDACTED, async_redact_data
from homeassistant.const import CONF_API_TOKEN
from homeassistant.core import HomeAssistant

from . import TroskoviConfigEntry

ENTRY_REDACT = {CONF_API_TOKEN, "title", "unique_id"}
# Gdje je vozilo, kamo se vozilo, registracija, mjesta kupnje goriva, vremena vožnji, iznosi i ID-evi.
DATA_REDACT = {
    "location", "fuel_nearby", "destination", "registration_plate", "address", "city", "place", "lat", "lng",
    "last_station", "station", "last_description", "note",
    "id", "started_at", "ended_at", "at", "last_fill_at", "odometer_at", "unlocked_at", "reached_at", "date", "due",
    "income", "expenses", "cost", "total", "total_cost", "fuel_cost", "last_amount", "mileage_reimbursement",
}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: TroskoviConfigEntry) -> dict[str, Any]:
    data = async_redact_data(entry.runtime_data.data, DATA_REDACT)
    # Ime korisnika i nazivi vozila; nazivi vrsta troška i trofeja ostaju.
    for item in (data["user"], *data["vehicles"].values()):
        if item.get("name"):
            item["name"] = REDACTED
    # Nazivi rokova sadrže korisnikovu napomenu (npr. broj police).
    for v in data["vehicles"].values():
        for d in (v.get("next_deadline"), *(v.get("deadlines") or [])):
            if d and d.get("name"):
                d["name"] = REDACTED
    # ID vozila je i ključ popisa.
    data["vehicles"] = {f"vehicle_{i}": v for i, v in enumerate(data["vehicles"].values(), 1)}
    return {"entry": async_redact_data(entry.as_dict(), ENTRY_REDACT), "data": data}
