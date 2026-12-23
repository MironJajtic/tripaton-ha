"""Senzori po vozilu (brojilo, kilometri, troškovi, potrošnja, gorivo, servis, rokovi) i računa."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfLength, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import TroskoviConfigEntry
from .coordinator import TroskoviCoordinator
from .entity import TroskoviAccountEntity, TroskoviEntity

Vehicle = dict[str, Any]


def _dist_unit(v: Vehicle) -> str:
    return UnitOfLength.MILES if v["units"]["distance"] == "mi" else UnitOfLength.KILOMETERS


def _currency(v: Vehicle) -> str:
    return v["units"]["currency"]


def _volume(v: Vehicle) -> str:
    return {"l": "L", "gal_us": "gal", "gal_uk": "gal", "kwh": "kWh"}.get(v["units"]["volume"], "L")


def _fuel_unit(v: Vehicle) -> str:
    """Cijene na postajama: po kilogramu za CNG, inače po litri."""
    near = v.get("fuel_nearby") or {}
    return f"{near.get('currency', 'EUR')}/{'kg' if near.get('fuel') == 'cng' else 'L'}"


def _forecast(v: Vehicle) -> dict[str, Any]:
    return v.get("fuel_forecast") or {}


def _trip_minutes(v: Vehicle) -> int | None:
    trip = v.get("active_trip")
    start = _ts(trip["started_at"]) if trip else None
    return None if start is None else max(0, int((dt_util.utcnow() - start).total_seconds() // 60))


def _ts(value: str | None) -> datetime | None:
    return dt_util.parse_datetime(value) if value else None


def _date(value: str | None) -> date | None:
    return dt_util.parse_date(value) if value else None


@dataclass(frozen=True, kw_only=True)
class TroskoviSensorDescription(SensorEntityDescription):
    value_fn: Callable[[Vehicle], Any]
    unit_fn: Callable[[Vehicle], str | None] | None = None
    attrs_fn: Callable[[Vehicle], dict[str, Any]] | None = None
    reset: str | None = None  # "month" | "year": brojač se vraća na nulu


SENSORS: tuple[TroskoviSensorDescription, ...] = (
    TroskoviSensorDescription(
        key="odometer", translation_key="odometer", icon="mdi:counter",
        device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=0, unit_fn=_dist_unit, value_fn=lambda v: v["odometer"],
    ),
    TroskoviSensorDescription(
        key="month_distance", translation_key="month_distance", icon="mdi:map-marker-distance",
        device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.TOTAL, reset="month",
        suggested_display_precision=0, unit_fn=_dist_unit, value_fn=lambda v: v["this_month"]["distance"],
    ),
    TroskoviSensorDescription(
        key="month_business_distance", translation_key="month_business_distance", icon="mdi:briefcase-outline",
        device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.TOTAL, reset="month",
        suggested_display_precision=0, unit_fn=_dist_unit, value_fn=lambda v: v["this_month"]["business_distance"],
    ),
    TroskoviSensorDescription(
        key="month_trips", translation_key="month_trips", icon="mdi:routes",
        state_class=SensorStateClass.TOTAL, reset="month", value_fn=lambda v: v["this_month"]["trips"],
    ),
    TroskoviSensorDescription(
        key="month_fuel_cost", translation_key="month_fuel_cost", icon="mdi:gas-station",
        device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL, reset="month",
        suggested_display_precision=2, unit_fn=_currency, value_fn=lambda v: v["this_month"]["fuel_cost"],
    ),
    TroskoviSensorDescription(
        key="month_total_cost", translation_key="month_total_cost", icon="mdi:cash-multiple",
        device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL, reset="month",
        suggested_display_precision=2, unit_fn=_currency, value_fn=lambda v: v["this_month"]["total_cost"],
        attrs_fn=lambda v: {c["code"] or c["name"]: c["total"] for c in v["this_month"].get("by_category") or []},
    ),
    TroskoviSensorDescription(
        key="year_distance", translation_key="year_distance", icon="mdi:map-marker-distance",
        device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.TOTAL, reset="year",
        suggested_display_precision=0, unit_fn=_dist_unit, value_fn=lambda v: v["this_year"]["distance"],
    ),
    TroskoviSensorDescription(
        key="year_total_cost", translation_key="year_total_cost", icon="mdi:cash-multiple",
        device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL, reset="year",
        suggested_display_precision=2, unit_fn=_currency, value_fn=lambda v: v["this_year"]["total_cost"],
    ),
    TroskoviSensorDescription(
        key="lifetime_total_cost", translation_key="lifetime_total_cost", icon="mdi:cash-multiple",
        device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL,
        suggested_display_precision=2, unit_fn=_currency, value_fn=lambda v: v["lifetime"]["total_cost"],
    ),
    TroskoviSensorDescription(
        key="cost_per_distance", translation_key="cost_per_distance", icon="mdi:cash-marker",
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=2,
        unit_fn=lambda v: f"{_currency(v)}/{v['units']['distance']}", value_fn=lambda v: v["this_year"]["cost_per_distance"],
    ),
    TroskoviSensorDescription(
        key="average_consumption", translation_key="average_consumption", icon="mdi:fuel",
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=2,
        unit_fn=lambda v: v["units"]["consumption"], value_fn=lambda v: v["fuel"]["average_consumption"],
    ),
    TroskoviSensorDescription(
        key="last_consumption", translation_key="last_consumption", icon="mdi:fuel",
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=2,
        unit_fn=lambda v: v["units"]["consumption"], value_fn=lambda v: v["fuel"]["last_consumption"],
    ),
    TroskoviSensorDescription(
        key="last_fuel_price", translation_key="last_fuel_price", icon="mdi:currency-eur",
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=3,
        unit_fn=lambda v: f"{_currency(v)}/{_volume(v)}", value_fn=lambda v: v["fuel"]["last_unit_price"],
        attrs_fn=lambda v: {"quantity": v["fuel"]["last_quantity"]},
    ),
    TroskoviSensorDescription(
        key="last_fill", translation_key="last_fill", icon="mdi:gas-station-outline",
        device_class=SensorDeviceClass.TIMESTAMP, value_fn=lambda v: _ts(v["fuel"]["last_fill_at"]),
    ),
    TroskoviSensorDescription(
        key="last_trip_distance", translation_key="last_trip_distance", icon="mdi:map-marker-path",
        device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1, unit_fn=_dist_unit,
        value_fn=lambda v: v["last_trip"]["distance"] if v["last_trip"] else None,
        attrs_fn=lambda v: {
            "destination": v["last_trip"]["destination"],
            "started_at": v["last_trip"]["started_at"],
            "ended_at": v["last_trip"]["ended_at"],
            "business": v["last_trip"]["is_business"],
            "cost": v["last_trip"]["cost"],
        } if v["last_trip"] else {},
    ),
    TroskoviSensorDescription(
        key="last_trip_end", translation_key="last_trip_end", icon="mdi:flag-checkered",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda v: _ts(v["last_trip"]["ended_at"]) if v["last_trip"] else None,
    ),
    TroskoviSensorDescription(
        key="active_trip_distance", translation_key="active_trip_distance", icon="mdi:car-arrow-right",
        device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1, unit_fn=_dist_unit,
        value_fn=lambda v: v["active_trip"]["distance"] if v["active_trip"] else 0,
    ),
    TroskoviSensorDescription(
        key="next_service_distance", translation_key="next_service_distance", icon="mdi:wrench-clock",
        device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0, unit_fn=_dist_unit,
        value_fn=lambda v: (v["next_service"] or {}).get("remaining"),
    ),
    TroskoviSensorDescription(
        key="next_service_date", translation_key="next_service_date", icon="mdi:calendar-wrench",
        device_class=SensorDeviceClass.DATE, value_fn=lambda v: _date((v["next_service"] or {}).get("date")),
    ),
    TroskoviSensorDescription(
        key="next_deadline", translation_key="next_deadline", icon="mdi:calendar-alert",
        device_class=SensorDeviceClass.DATE, value_fn=lambda v: _date((v.get("next_deadline") or {}).get("due")),
        attrs_fn=lambda v: {
            "kind": (v.get("next_deadline") or {}).get("kind"),
            "name": (v.get("next_deadline") or {}).get("name"),
            "days": (v.get("next_deadline") or {}).get("days"),
            "deadlines": [{"name": d["name"], "due": d["due"], "days": d["days"]} for d in v.get("deadlines") or []],
        },
    ),
    TroskoviSensorDescription(
        key="tank_capacity", translation_key="tank_capacity", icon="mdi:gas-station",
        entity_category=EntityCategory.DIAGNOSTIC, entity_registry_enabled_default=False,
        unit_fn=_volume, value_fn=lambda v: v["tank_capacity"],
    ),
    # Razdoblja: količina goriva, potrošnja, prihodi, godišnji i ukupni brojači.
    TroskoviSensorDescription(
        key="month_fuel_quantity", translation_key="month_fuel_quantity", icon="mdi:gas-station",
        state_class=SensorStateClass.TOTAL, reset="month", suggested_display_precision=1,
        unit_fn=_volume, value_fn=lambda v: v["this_month"].get("fuel_quantity"),
    ),
    TroskoviSensorDescription(
        key="year_fuel_quantity", translation_key="year_fuel_quantity", icon="mdi:gas-station",
        state_class=SensorStateClass.TOTAL, reset="year", suggested_display_precision=1,
        unit_fn=_volume, value_fn=lambda v: v["this_year"].get("fuel_quantity"),
    ),
    TroskoviSensorDescription(
        key="month_consumption", translation_key="month_consumption", icon="mdi:fuel",
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=2,
        unit_fn=lambda v: v["units"]["consumption"], value_fn=lambda v: v["this_month"].get("consumption"),
    ),
    TroskoviSensorDescription(
        key="year_consumption", translation_key="year_consumption", icon="mdi:fuel",
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=2,
        unit_fn=lambda v: v["units"]["consumption"], value_fn=lambda v: v["this_year"].get("consumption"),
    ),
    TroskoviSensorDescription(
        key="year_business_distance", translation_key="year_business_distance", icon="mdi:briefcase-outline",
        device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.TOTAL, reset="year",
        suggested_display_precision=0, unit_fn=_dist_unit, value_fn=lambda v: v["this_year"]["business_distance"],
    ),
    TroskoviSensorDescription(
        key="year_trips", translation_key="year_trips", icon="mdi:routes",
        state_class=SensorStateClass.TOTAL, reset="year", value_fn=lambda v: v["this_year"]["trips"],
    ),
    TroskoviSensorDescription(
        key="year_fuel_cost", translation_key="year_fuel_cost", icon="mdi:gas-station",
        device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL, reset="year",
        suggested_display_precision=2, unit_fn=_currency, value_fn=lambda v: v["this_year"]["fuel_cost"],
    ),
    TroskoviSensorDescription(
        key="month_income", translation_key="month_income", icon="mdi:cash-plus",
        device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL, reset="month",
        suggested_display_precision=2, unit_fn=_currency, value_fn=lambda v: v["this_month"].get("income"),
    ),
    TroskoviSensorDescription(
        key="year_income", translation_key="year_income", icon="mdi:cash-plus",
        device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL, reset="year",
        suggested_display_precision=2, unit_fn=_currency, value_fn=lambda v: v["this_year"].get("income"),
    ),
    TroskoviSensorDescription(
        key="lifetime_distance", translation_key="lifetime_distance", icon="mdi:map-marker-distance",
        device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=0, unit_fn=_dist_unit, value_fn=lambda v: v["lifetime"]["distance"],
    ),
    TroskoviSensorDescription(
        key="lifetime_trips", translation_key="lifetime_trips", icon="mdi:routes",
        state_class=SensorStateClass.TOTAL_INCREASING, value_fn=lambda v: v["lifetime"]["trips"],
    ),
    # Servis i putovanje u tijeku.
    TroskoviSensorDescription(
        key="next_service_days", translation_key="next_service_days", icon="mdi:calendar-wrench",
        device_class=SensorDeviceClass.DURATION, state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.DAYS, suggested_display_precision=0,
        value_fn=lambda v: (v["next_service"] or {}).get("days_remaining"),
    ),
    TroskoviSensorDescription(
        key="active_trip_start", translation_key="active_trip_start", icon="mdi:car-clock",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda v: _ts(v["active_trip"]["started_at"]) if v["active_trip"] else None,
    ),
    TroskoviSensorDescription(
        key="active_trip_duration", translation_key="active_trip_duration", icon="mdi:timer-outline",
        device_class=SensorDeviceClass.DURATION, state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.MINUTES, suggested_display_precision=0,
        value_fn=lambda v: _trip_minutes(v) or 0,
    ),
    TroskoviSensorDescription(
        key="odometer_updated", translation_key="odometer_updated", icon="mdi:counter",
        device_class=SensorDeviceClass.TIMESTAMP, entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda v: _ts(v.get("odometer_at")),
    ),
    # Procjena sljedećeg tankiranja (iz navika: razmak, potrošnja i tempo vožnje).
    TroskoviSensorDescription(
        key="fuel_range", translation_key="fuel_range", icon="mdi:gas-station-outline",
        device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0, unit_fn=_dist_unit, value_fn=lambda v: _forecast(v).get("remaining"),
        attrs_fn=lambda v: {
            k: _forecast(v).get(k)
            for k in ("usual_distance", "usual_days", "distance_per_day", "driven", "by_pace", "last_fill_at")
        } if _forecast(v) else {},
    ),
    TroskoviSensorDescription(
        key="fuel_level", translation_key="fuel_level", icon="mdi:gauge",
        state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=PERCENTAGE,
        value_fn=lambda v: _forecast(v).get("percent_left"),
    ),
    TroskoviSensorDescription(
        key="fuel_days_remaining", translation_key="fuel_days_remaining", icon="mdi:calendar-clock",
        device_class=SensorDeviceClass.DURATION, state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.DAYS, suggested_display_precision=0,
        value_fn=lambda v: _forecast(v).get("days_remaining"),
    ),
    TroskoviSensorDescription(
        key="next_refuel_date", translation_key="next_refuel_date", icon="mdi:calendar-arrow-right",
        device_class=SensorDeviceClass.DATE, value_fn=lambda v: _date(_forecast(v).get("date")),
    ),
    # Zadnje tankiranje i ukupno (kao dnevnik goriva): količina, iznos, postaja, km od tankiranja.
    TroskoviSensorDescription(
        key="fuel_type", translation_key="fuel_type", icon="mdi:gas-station",
        value_fn=lambda v: v.get("fuel_type_name") or v.get("fuel_type"),
        attrs_fn=lambda v: {"code": v.get("fuel_type")},
    ),
    TroskoviSensorDescription(
        key="distance_since_fill", translation_key="distance_since_fill", icon="mdi:map-marker-distance",
        device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0, unit_fn=_dist_unit, value_fn=lambda v: v["fuel"].get("distance_since_fill"),
        attrs_fn=lambda v: {"fill_odometer": v["fuel"].get("last_odometer")},
    ),
    TroskoviSensorDescription(
        key="last_fill_quantity", translation_key="last_fill_quantity", icon="mdi:gas-station",
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=2,
        unit_fn=_volume, value_fn=lambda v: v["fuel"].get("last_quantity"),
    ),
    TroskoviSensorDescription(
        key="last_fill_amount", translation_key="last_fill_amount", icon="mdi:cash",
        # Iznos jednog tankiranja (ne zbroj): measurement, pa radi i srednja vrijednost u statistikama.
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2, unit_fn=_currency, value_fn=lambda v: v["fuel"].get("last_amount"),
        attrs_fn=lambda v: {
            "quantity": v["fuel"].get("last_quantity"), "unit_price": v["fuel"].get("last_unit_price"),
            "full_tank": v["fuel"].get("last_full_tank"), "fuel": v["fuel"].get("last_fuel_name"),
            "station": v["fuel"].get("last_station"), "description": v["fuel"].get("last_description"),
            "at": v["fuel"].get("last_fill_at"),
        },
    ),
    TroskoviSensorDescription(
        key="last_fill_station", translation_key="last_fill_station", icon="mdi:gas-station-outline",
        value_fn=lambda v: v["fuel"].get("last_station"),
    ),
    TroskoviSensorDescription(
        key="lowest_fuel_price", translation_key="lowest_fuel_price", icon="mdi:currency-eur-off",
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=3,
        unit_fn=lambda v: f"{_currency(v)}/{_volume(v)}", value_fn=lambda v: (v["fuel"].get("lowest_unit_price") or {}).get("price"),
        attrs_fn=lambda v: {k: (v["fuel"].get("lowest_unit_price") or {}).get(k) for k in ("at", "station")},
    ),
    TroskoviSensorDescription(
        key="lifetime_fuel_quantity", translation_key="lifetime_fuel_quantity", icon="mdi:gas-station",
        state_class=SensorStateClass.TOTAL_INCREASING, suggested_display_precision=1,
        unit_fn=_volume, value_fn=lambda v: v["lifetime"].get("fuel_quantity"),
    ),
    TroskoviSensorDescription(
        key="lifetime_fuel_cost", translation_key="lifetime_fuel_cost", icon="mdi:gas-station",
        device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL,
        suggested_display_precision=2, unit_fn=_currency, value_fn=lambda v: v["lifetime"].get("fuel_cost"),
    ),
    TroskoviSensorDescription(
        key="lifetime_fills", translation_key="lifetime_fills", icon="mdi:counter",
        state_class=SensorStateClass.TOTAL_INCREASING, value_fn=lambda v: v["lifetime"].get("fills"),
    ),
    # Najjeftinija postaja za gorivo vozila (oko vozila ako dijeli lokaciju, inače oko doma).
    TroskoviSensorDescription(
        key="cheapest_fuel", translation_key="cheapest_fuel", icon="mdi:sale",
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=3,
        unit_fn=_fuel_unit, value_fn=lambda v: (v.get("fuel_nearby") or {}).get("price"),
        attrs_fn=lambda v: {
            "station": n["name"], "brand": n["brand"], "address": n["address"], "city": n["city"],
            "latitude": n["lat"], "longitude": n["lng"], "distance_km": n["distance_km"],
            "average_price": n["average"], "max_price": n["max"], "stations": n["count"],
            "radius_km": n["radius_km"], "near": n["near"], "fuel": n["fuel"], "updated_at": n["updated_at"],
        } if (n := v.get("fuel_nearby")) else {},
    ),
)


User = dict[str, Any]


@dataclass(frozen=True, kw_only=True)
class TroskoviAccountSensorDescription(SensorEntityDescription):
    value_fn: Callable[[User], Any]
    attrs_fn: Callable[[User], dict[str, Any]] | None = None
    currency: bool = False
    reset: str | None = None


def _period(u: User, period: str, key: str) -> Any:
    return (u.get(period) or {}).get(key)


ACCOUNT_SENSORS: tuple[TroskoviAccountSensorDescription, ...] = (
    TroskoviAccountSensorDescription(
        key="reports_draft", translation_key="reports_draft", icon="mdi:file-document-edit-outline",
        state_class=SensorStateClass.MEASUREMENT, value_fn=lambda u: (u.get("reports") or {}).get("draft"),
    ),
    TroskoviAccountSensorDescription(
        key="reports_submitted", translation_key="reports_submitted", icon="mdi:file-send-outline",
        state_class=SensorStateClass.MEASUREMENT, value_fn=lambda u: (u.get("reports") or {}).get("submitted"),
    ),
    TroskoviAccountSensorDescription(
        key="reports_approved", translation_key="reports_approved", icon="mdi:file-check-outline",
        state_class=SensorStateClass.MEASUREMENT, value_fn=lambda u: (u.get("reports") or {}).get("approved"),
    ),
    TroskoviAccountSensorDescription(
        key="notifications_unread", translation_key="notifications_unread", icon="mdi:bell-badge-outline",
        state_class=SensorStateClass.MEASUREMENT, value_fn=lambda u: u.get("notifications_unread"),
    ),
    TroskoviAccountSensorDescription(
        key="month_reimbursement", translation_key="month_reimbursement", icon="mdi:cash-refund",
        device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL, reset="month",
        suggested_display_precision=2, currency=True, value_fn=lambda u: _period(u, "this_month", "mileage_reimbursement"),
        attrs_fn=lambda u: {"reimbursable_km": _period(u, "this_month", "reimbursable_distance_km")},
    ),
    TroskoviAccountSensorDescription(
        key="year_reimbursement", translation_key="year_reimbursement", icon="mdi:cash-refund",
        device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL, reset="year",
        suggested_display_precision=2, currency=True, value_fn=lambda u: _period(u, "this_year", "mileage_reimbursement"),
        attrs_fn=lambda u: {"reimbursable_km": _period(u, "this_year", "reimbursable_distance_km")},
    ),
    TroskoviAccountSensorDescription(
        key="month_business_km", translation_key="month_business_km", icon="mdi:briefcase-outline",
        device_class=SensorDeviceClass.DISTANCE, state_class=SensorStateClass.TOTAL, reset="month",
        native_unit_of_measurement=UnitOfLength.KILOMETERS, suggested_display_precision=0,
        value_fn=lambda u: _period(u, "this_month", "business_distance_km"),
        attrs_fn=lambda u: {"private_km": _period(u, "this_month", "private_distance_km")},
    ),
    TroskoviAccountSensorDescription(
        key="month_expenses", translation_key="month_expenses", icon="mdi:cash-multiple",
        device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL, reset="month",
        suggested_display_precision=2, currency=True, value_fn=lambda u: _period(u, "this_month", "expenses"),
        attrs_fn=lambda u: {"income": _period(u, "this_month", "income")},
    ),
    TroskoviAccountSensorDescription(
        key="year_expenses", translation_key="year_expenses", icon="mdi:cash-multiple",
        device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL, reset="year",
        suggested_display_precision=2, currency=True, value_fn=lambda u: _period(u, "this_year", "expenses"),
        attrs_fn=lambda u: {"income": _period(u, "this_year", "income")},
    ),
)


def _last_reset(reset: str | None) -> datetime | None:
    if reset is None:
        return None
    today = dt_util.start_of_local_day()
    return today.replace(day=1) if reset == "month" else today.replace(month=1, day=1)


async def async_setup_entry(hass: HomeAssistant, entry: TroskoviConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    known: set[str] = set()
    # Stariji server ne šalje podatke računa: tada nema ni tih senzora.
    if "reports" in (coordinator.data.get("user") or {}):
        async_add_entities(TroskoviAccountSensor(coordinator, d) for d in ACCOUNT_SENSORS)

    @callback
    def _add_new() -> None:
        new = [vid for vid in coordinator.data["vehicles"] if vid not in known]
        known.update(new)
        if new:
            async_add_entities(TroskoviSensor(coordinator, vid, d) for vid in new for d in SENSORS)

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))

    # Trofeji i postignuća (stranica Trofeji): jedan senzor po trofeju i po postignuću, sa slikom.
    trophies_known: set[str] = set()

    @callback
    def _add_trophies() -> None:
        t = (coordinator.data.get("user") or {}).get("trophies")
        if not t:
            return
        new: list[SensorEntity] = []
        if "summary" not in trophies_known:
            trophies_known.add("summary")
            new.append(TroskoviTrophySummary(coordinator))
        for kind, items in (("trophy", t.get("achievements") or []), ("achievement", t.get("ladders") or [])):
            for item in items:
                key = f"{kind}_{item['code']}"
                if key not in trophies_known:
                    trophies_known.add(key)
                    new.append(TroskoviTrophySensor(coordinator, kind, item["code"]))
        if new:
            async_add_entities(new)

    _add_trophies()
    entry.async_on_unload(coordinator.async_add_listener(_add_trophies))


class TroskoviSensor(TroskoviEntity, SensorEntity):
    entity_description: TroskoviSensorDescription

    def __init__(self, coordinator: TroskoviCoordinator, vehicle_id: str, description: TroskoviSensorDescription) -> None:
        super().__init__(coordinator, vehicle_id, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        v = self.vehicle
        return None if v is None else self.entity_description.value_fn(v)

    @property
    def native_unit_of_measurement(self) -> str | None:
        v = self.vehicle
        fn = self.entity_description.unit_fn
        if fn is None:
            return self.entity_description.native_unit_of_measurement
        return fn(v) if v is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        v = self.vehicle
        fn = self.entity_description.attrs_fn
        return fn(v) if v is not None and fn is not None else None

    @property
    def last_reset(self) -> datetime | None:
        return _last_reset(self.entity_description.reset)


class TroskoviAccountSensor(TroskoviAccountEntity, SensorEntity):
    entity_description: TroskoviAccountSensorDescription

    def __init__(self, coordinator: TroskoviCoordinator, description: TroskoviAccountSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.user)

    @property
    def native_unit_of_measurement(self) -> str | None:
        if self.entity_description.currency:
            return self.user.get("currency") or "EUR"
        return self.entity_description.native_unit_of_measurement

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        fn = self.entity_description.attrs_fn
        return fn(self.user) if fn is not None else None

    @property
    def last_reset(self) -> datetime | None:
        return _last_reset(self.entity_description.reset)


# Trofeji (achievements) i postignuća po razinama (ladders); nazivi entiteta iz prijevoda, a za
# trofej koji integracija još ne zna (noviji server) iz naziva koji šalje server.
TROPHY_CODES = frozenset({
    "first_trip", "first_fill", "km_1000", "trips_10", "first_receipt", "first_report", "places_5", "abroad", "long_haul",
    "early_bird", "night_owl", "eco", "team_player", "trips_100", "km_10000", "countries_5", "earth",
})
ACHIEVEMENT_CODES = frozenset({"fills", "distance", "trips", "lawful", "smooth", "receipts"})


def _picture(coordinator: TroskoviCoordinator, path: str | None) -> str | None:
    """Slika trofeja sa servera (relativna adresa u odgovoru)."""
    url = coordinator.client.url
    if not isinstance(path, str) or not path:
        return None
    if path.startswith("/") and not path.startswith("//"):
        return f"{url}{path}"
    # Preglednik bi tuđu adresu učitao pri svakom prikazu kartice.
    return path if path.startswith(f"{url}/") else None


class TroskoviTrophySensor(TroskoviAccountEntity, SensorEntity):
    """Trofej (napredak u %) ili postignuće po razinama (dosegnuta razina), sa slikom kao u aplikaciji."""

    def __init__(self, coordinator: TroskoviCoordinator, kind: str, code: str) -> None:
        super().__init__(coordinator, f"{kind}_{code}")
        self.kind = kind
        self.code = code
        known = TROPHY_CODES if kind == "trophy" else ACHIEVEMENT_CODES
        if code in known:
            self._attr_translation_key = f"{kind}_{code}"
        else:
            self._attr_name = (self.item or {}).get("title") or code
        if kind == "trophy":
            self._attr_native_unit_of_measurement = PERCENTAGE
        self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def item(self) -> dict[str, Any] | None:
        t = self.user.get("trophies") or {}
        items = t.get("achievements" if self.kind == "trophy" else "ladders") or []
        return next((i for i in items if i.get("code") == self.code), None)

    @property
    def available(self) -> bool:
        return super().available and self.item is not None

    @property
    def native_value(self) -> Any:
        i = self.item
        if i is None:
            return None
        return i.get("progress") if self.kind == "trophy" else i.get("level")

    @property
    def entity_picture(self) -> str | None:
        return _picture(self.coordinator, (self.item or {}).get("picture"))

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        i = self.item
        if i is None:
            return None
        if self.kind == "trophy":
            keys = ("title", "description", "unlocked", "unlocked_at")
        else:
            keys = ("title", "description", "levels", "value", "unit", "next", "next_description", "progress", "reached_at")
        return {k: i.get(k) for k in keys} | {"picture": self.entity_picture}


class TroskoviTrophySummary(TroskoviAccountEntity, SensorEntity):
    """Broj otključanih trofeja; slika je zadnji otključani, a popis svih je u atributima."""

    _attr_translation_key = "trophies"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: TroskoviCoordinator) -> None:
        super().__init__(coordinator, "trophies")

    @property
    def trophies(self) -> dict[str, Any]:
        return self.user.get("trophies") or {}

    @property
    def native_value(self) -> Any:
        return self.trophies.get("unlocked")

    @property
    def entity_picture(self) -> str | None:
        return _picture(self.coordinator, (self.trophies.get("latest") or {}).get("picture"))

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        t = self.trophies
        latest = t.get("latest") or {}
        return {
            "total": t.get("total"),
            "latest": latest.get("title"),
            "latest_at": latest.get("unlocked_at"),
            "trophies": [
                {"title": a["title"], "unlocked": a["unlocked"], "unlocked_at": a.get("unlocked_at"),
                 "progress": a["progress"], "picture": _picture(self.coordinator, a.get("picture"))}
                for a in t.get("achievements") or []
            ],
            "achievements": [
                {"title": l["title"], "level": l["level"], "levels": l["levels"], "description": l.get("description"),
                 "picture": _picture(self.coordinator, l.get("picture"))}
                for l in t.get("ladders") or []
            ],
        }
