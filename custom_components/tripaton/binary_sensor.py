"""Putovanje u tijeku, tankiranje uskoro i servis uskoro."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import TroskoviConfigEntry
from .entity import TroskoviEntity

Vehicle = dict[str, Any]


@dataclass(frozen=True, kw_only=True)
class TroskoviBinaryDescription(BinarySensorEntityDescription):
    is_on_fn: Callable[[Vehicle], bool | None]
    attrs_fn: Callable[[Vehicle], dict[str, Any] | None] | None = None


def _trip_attrs(v: Vehicle) -> dict[str, Any] | None:
    trip = v.get("active_trip")
    if not trip:
        return None
    return {"started_at": trip["started_at"], "distance": trip["distance"], "destination": trip["destination"]}


def _service_attrs(v: Vehicle) -> dict[str, Any] | None:
    ns = v.get("next_service")
    if not ns:
        return None
    overdue = (ns.get("remaining") is not None and ns["remaining"] < 0) or (
        ns.get("days_remaining") is not None and ns["days_remaining"] < 0
    )
    return {"remaining": ns.get("remaining"), "days_remaining": ns.get("days_remaining"), "date": ns.get("date"), "overdue": overdue}


def _refuel_attrs(v: Vehicle) -> dict[str, Any] | None:
    f = v.get("fuel_forecast")
    if not f:
        return None
    return {"remaining": f["remaining"], "percent_left": f["percent_left"], "days_remaining": f["days_remaining"], "date": f["date"]}


BINARY_SENSORS: tuple[TroskoviBinaryDescription, ...] = (
    TroskoviBinaryDescription(
        key="trip_active", translation_key="trip_active", device_class=BinarySensorDeviceClass.MOVING,
        is_on_fn=lambda v: bool(v["trip_active"]), attrs_fn=_trip_attrs,
    ),
    # Isti prag kao podsjetnik: 15 % uobičajenog dometa ili 2 dana.
    TroskoviBinaryDescription(
        key="refuel_due", translation_key="refuel_due", icon="mdi:gas-station-in-use",
        is_on_fn=lambda v: bool((v.get("fuel_forecast") or {}).get("due")), attrs_fn=_refuel_attrs,
    ),
    # Je li zadnje tankiranje bilo do punog spremnika (potrošnja se računa od punog do punog).
    TroskoviBinaryDescription(
        key="last_fill_full", translation_key="last_fill_full", icon="mdi:gas-station",
        is_on_fn=lambda v: v["fuel"].get("last_full_tank"),
    ),
    # Isti prag kao podsjetnik: 500 km ili 14 dana do servisa.
    TroskoviBinaryDescription(
        key="service_due", translation_key="service_due", icon="mdi:car-wrench",
        device_class=BinarySensorDeviceClass.PROBLEM,
        is_on_fn=lambda v: bool(v.get("service_due")), attrs_fn=_service_attrs,
    ),
)


async def async_setup_entry(hass: HomeAssistant, entry: TroskoviConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new() -> None:
        new = [vid for vid in coordinator.data["vehicles"] if vid not in known]
        known.update(new)
        if new:
            async_add_entities(TroskoviBinarySensor(coordinator, vid, d) for vid in new for d in BINARY_SENSORS)

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))


class TroskoviBinarySensor(TroskoviEntity, BinarySensorEntity):
    entity_description: TroskoviBinaryDescription

    def __init__(self, coordinator, vehicle_id: str, description: TroskoviBinaryDescription) -> None:
        super().__init__(coordinator, vehicle_id, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        v = self.vehicle
        return None if v is None else self.entity_description.is_on_fn(v)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        v = self.vehicle
        fn = self.entity_description.attrs_fn
        return fn(v) if v is not None and fn is not None else None
