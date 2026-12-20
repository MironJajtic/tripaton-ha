"""Zadnja poznata lokacija vozila (samo ako je korisnik dopustio dijeljenje u Tripatonu)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.device_tracker import SourceType, TrackerEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TroskoviConfigEntry
from .entity import TroskoviEntity


async def async_setup_entry(hass: HomeAssistant, entry: TroskoviConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new() -> None:
        new = [vid for vid in coordinator.data["vehicles"] if vid not in known]
        known.update(new)
        if new:
            async_add_entities(VehicleTracker(coordinator, vid) for vid in new)

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))


class VehicleTracker(TroskoviEntity, TrackerEntity):
    """Lokacija: zadnja GPS točka putovanja u tijeku ili kraj zadnjeg putovanja."""

    _attr_translation_key = "location"
    _attr_icon = "mdi:car"

    def __init__(self, coordinator, vehicle_id: str) -> None:
        super().__init__(coordinator, vehicle_id, "location")

    @property
    def _location(self) -> dict[str, Any] | None:
        return (self.vehicle or {}).get("location")

    @property
    def available(self) -> bool:
        # Bez dopuštenja (Tripaton: Račun, Home Assistant) entitet nije dostupan.
        return super().available and bool((self.coordinator.data.get("user") or {}).get("share_location"))

    @property
    def source_type(self) -> SourceType:
        return SourceType.GPS

    @property
    def latitude(self) -> float | None:
        loc = self._location
        return loc["lat"] if loc else None

    @property
    def longitude(self) -> float | None:
        loc = self._location
        return loc["lng"] if loc else None

    @property
    def location_accuracy(self) -> float:
        loc = self._location
        return float(loc.get("accuracy") or 0) if loc else 0

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        loc = self._location
        if not loc:
            return None
        return {k: loc.get(k) for k in ("at", "source", "speed_kmh", "place", "address")}
