"""Entiteti po vozilu, greške servera, novo vozilo, dijagnostika."""

import copy
import json
from unittest.mock import patch

import aiohttp

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.helpers import device_registry as dr, entity_registry as er

from custom_components.tripaton.const import DOMAIN
from custom_components.tripaton.diagnostics import async_get_config_entry_diagnostics
from custom_components.tripaton.sensor import _picture

from .conftest import ENDPOINT


async def _setup(hass, aioclient_mock, entry, payload):
    aioclient_mock.get(ENDPOINT, json=payload)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_sensors(hass, aioclient_mock, payload, entry):
    await _setup(hass, aioclient_mock, entry, payload)
    octavia = payload["data"]["vehicles"][0]

    odo = hass.states.get("sensor.octavia_odometer")
    assert float(odo.state) == octavia["odometer"]
    assert odo.attributes["unit_of_measurement"] == "km"
    assert odo.attributes["state_class"] == "total_increasing"
    assert odo.attributes["device_class"] == "distance"

    avg = hass.states.get("sensor.octavia_average_consumption")
    assert float(avg.state) == octavia["fuel"]["average_consumption"]
    assert avg.attributes["unit_of_measurement"] == "L/100 km"

    fuel = hass.states.get("sensor.octavia_fuel_cost_this_month")
    assert float(fuel.state) == octavia["this_month"]["fuel_cost"]
    assert fuel.attributes["unit_of_measurement"] == "EUR"
    assert fuel.attributes["device_class"] == "monetary"
    assert fuel.attributes["last_reset"].endswith("T00:00:00+00:00") or "last_reset" in fuel.attributes

    assert hass.states.get("sensor.octavia_last_fuel_price").attributes["unit_of_measurement"] == "EUR/L"
    assert hass.states.get("sensor.octavia_cost_per_distance").attributes["unit_of_measurement"] == "EUR/km"
    assert float(hass.states.get("sensor.octavia_distance_to_service").state) == 14950.0
    assert hass.states.get("sensor.octavia_next_service_date").state == "2027-05-01"
    deadline = hass.states.get("sensor.octavia_next_deadline")
    assert deadline.state == "2027-03-14"
    assert deadline.attributes["kind"] == "registration"
    assert len(deadline.attributes["deadlines"]) == 2
    last = hass.states.get("sensor.octavia_last_trip_distance")
    assert float(last.state) == octavia["last_trip"]["distance"]
    assert last.attributes["destination"] == octavia["last_trip"]["destination"]
    assert hass.states.get("sensor.octavia_last_refuel").state != "unknown"
    # Zadnje tankiranje i ukupno (kao dnevnik goriva).
    assert hass.states.get("sensor.octavia_fuel_type").state == "Dizel"
    since = hass.states.get("sensor.octavia_distance_since_refuel")
    assert float(since.state) == 514.0
    assert since.attributes["unit_of_measurement"] == "km"
    amount = hass.states.get("sensor.octavia_last_refuel_amount")
    assert float(amount.state) == 62.01
    assert amount.attributes["unit_of_measurement"] == "EUR"
    assert amount.attributes["station"] == "Petrol - Zlatar"
    assert float(hass.states.get("sensor.octavia_last_refuel_quantity").state) == 42.5
    assert hass.states.get("sensor.octavia_last_refuel_station").state == "Petrol - Zlatar"
    assert hass.states.get("binary_sensor.octavia_last_refuel_full_tank").state == STATE_ON
    lowest = hass.states.get("sensor.octavia_lowest_fuel_price")
    assert float(lowest.state) == 1.05
    assert lowest.attributes["unit_of_measurement"] == "EUR/L"
    assert lowest.attributes["station"] == "INA Zabok"
    assert float(hass.states.get("sensor.octavia_total_fuel_quantity").state) == octavia["lifetime"]["fuel_quantity"]
    assert float(hass.states.get("sensor.octavia_total_fuel_cost").state) == octavia["lifetime"]["fuel_cost"]
    assert int(hass.states.get("sensor.octavia_total_refuels").state) == 172

    assert hass.states.get("binary_sensor.octavia_trip_in_progress").state == STATE_OFF
    golf = hass.states.get("binary_sensor.golf_trip_in_progress")
    assert golf.state == STATE_ON
    assert golf.attributes["destination"] == "Rijeka"
    assert float(hass.states.get("sensor.golf_current_trip_distance").state) == 12.3
    # Vozilo bez potrošnje: nepoznato, ne nula.
    assert hass.states.get("sensor.golf_average_consumption").state == "unknown"

    devices = [d for d in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id) if d.model != "Account"]
    assert {d.name for d in devices} == {"Octavia", "Golf"}
    assert {d.manufacturer for d in devices} == {"Škoda", "Volkswagen"}
    devices_vehicles = {d.name for d in devices}
    assert {"Octavia", "Golf"} <= devices_vehicles
    # Spremnik je dijagnostički i po zadanom isključen.
    reg = er.async_get(hass)
    tank = next(e for e in er.async_entries_for_config_entry(reg, entry.entry_id) if e.unique_id.endswith("_tank_capacity"))
    assert tank.disabled_by is not None


async def test_server_down_marks_unavailable(hass, aioclient_mock, payload, entry):
    await _setup(hass, aioclient_mock, entry, payload)
    aioclient_mock.clear_requests()
    aioclient_mock.get(ENDPOINT, status=502)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.octavia_odometer").state == STATE_UNAVAILABLE


async def test_revoked_token_starts_reauth(hass, aioclient_mock, payload, entry):
    await _setup(hass, aioclient_mock, entry, payload)
    aioclient_mock.clear_requests()
    aioclient_mock.get(ENDPOINT, status=401)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress()
    assert any(f["context"]["source"] == "reauth" for f in flows)


async def test_first_refresh_failure_retries(hass, aioclient_mock, entry):
    aioclient_mock.get(ENDPOINT, status=500)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_new_vehicle_added(hass, aioclient_mock, payload, entry):
    await _setup(hass, aioclient_mock, entry, payload)
    more = copy.deepcopy(payload)
    extra = copy.deepcopy(more["data"]["vehicles"][0])
    extra.update(id="00000000-0000-4000-8000-000000000001", name="Kombi", make="Renault", model="Trafic")
    more["data"]["vehicles"].append(extra)
    aioclient_mock.clear_requests()
    aioclient_mock.get(ENDPOINT, json=more)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.kombi_odometer") is not None
    assert hass.states.get("binary_sensor.kombi_trip_in_progress") is not None


async def test_other_server_token_is_not_sent(hass, aioclient_mock, payload, entry):
    """Unos sa starom adresom servera: traži se novi token, stari se nikamo ne šalje."""
    aioclient_mock.get(ENDPOINT, json=payload)
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, data={**entry.data, "url": "https://moj-server.example.com"})
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert aioclient_mock.call_count == 0
    assert any(f["context"]["source"] == "reauth" for f in hass.config_entries.flow.async_progress())


async def test_errors_do_not_log_home_location(hass, aioclient_mock, entry, caplog):
    aioclient_mock.get(ENDPOINT, exc=aiohttp.ClientPayloadError(f"{ENDPOINT}?lat=45.815&lng=15.982"))
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert "ClientPayloadError" in entry.reason
    assert "45.815" not in entry.reason
    assert "45.815" not in caplog.text


async def test_too_large_answer(hass, aioclient_mock, entry):
    aioclient_mock.get(ENDPOINT, text="[" + " " * (5 * 1024 * 1024) + "]")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_no_redirects_and_foreign_pictures(hass, aioclient_mock, payload, entry):
    payload["data"]["user"]["trophies"]["latest"]["picture"] = "https://example.com/x.svg"
    with patch.object(aioclient_mock, "match_request", wraps=aioclient_mock.match_request) as request:
        await _setup(hass, aioclient_mock, entry, payload)
    assert request.call_args.kwargs["allow_redirects"] is False
    summary = hass.states.get("sensor.tripaton_test_vozac_trophies_unlocked")
    assert "entity_picture" not in summary.attributes
    client = entry.runtime_data
    assert _picture(client, "//example.com/x.svg") is None
    assert _picture(client, "https://tripaton.com.example.com/x.svg") is None
    assert _picture(client, "https://tripaton.com/x.svg") == "https://tripaton.com/x.svg"


async def test_diagnostics_redact_token(hass, aioclient_mock, payload, entry):
    payload["data"]["vehicles"][0]["next_deadline"]["name"] = "Polica 998877"
    payload["data"]["vehicles"][0]["deadlines"][0]["name"] = "Polica 998877"
    await _setup(hass, aioclient_mock, entry, payload)
    octavia = payload["data"]["vehicles"][0]
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["data"]["user"]["id"] == "**REDACTED**"
    assert diag["data"]["user"]["this_month"]["expenses"] == "**REDACTED**"
    assert diag["entry"]["data"]["api_token"] == "**REDACTED**"
    assert len(diag["data"]["vehicles"]) == 2
    text = json.dumps(diag, default=str, ensure_ascii=False)
    for secret in ("Octavia", "Rijeka", "45.815", "Trg bana", "Petrol - Zlatar", "Planinska", "Test Vozač", "998877", octavia["id"], octavia["last_trip"]["started_at"], octavia["last_trip"]["id"]):
        assert secret not in text, secret
    assert next(iter(diag["data"]["vehicles"].values()))["odometer"] == 100500.0
    # Podaci entiteta ostaju netaknuti.
    assert next(iter(entry.runtime_data.data["vehicles"].values()))["name"] == "Octavia"


async def test_unload(hass, aioclient_mock, payload, entry):
    await _setup(hass, aioclient_mock, entry, payload)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_croatian_entity_ids(hass, aioclient_mock, payload, entry):
    """ID-evi iz primjera u README-u (HA na hrvatskom)."""
    hass.config.language = "hr"
    await _setup(hass, aioclient_mock, entry, payload)
    for entity_id in (
        "sensor.octavia_brojilo",
        "sensor.octavia_do_servisa",
        "sensor.octavia_ukupni_troskovi",
        "sensor.octavia_prosjecna_potrosnja",
        "binary_sensor.octavia_putovanje_u_tijeku",
        "binary_sensor.octavia_uskoro_tankiranje",
        "binary_sensor.octavia_uskoro_servis",
        "sensor.octavia_procijenjeni_domet",
        "sensor.octavia_procijenjeno_gorivo_u_spremniku",
        "sensor.octavia_najjeftinije_gorivo_u_blizini",
        "sensor.octavia_troskovi_ovaj_mjesec",
        "device_tracker.octavia_lokacija",
        "sensor.tripaton_test_vozac_loco_naknada_ovaj_mjesec",
    ):
        assert hass.states.get(entity_id) is not None, entity_id
    assert hass.states.get("sensor.octavia_brojilo").name == "Octavia Brojilo"


async def test_forecast_service_and_period_sensors(hass, aioclient_mock, payload, entry):
    await _setup(hass, aioclient_mock, entry, payload)
    octavia = payload["data"]["vehicles"][0]

    rng = hass.states.get("sensor.octavia_estimated_range")
    assert float(rng.state) == 86.0
    assert rng.attributes["unit_of_measurement"] == "km"
    assert rng.attributes["usual_distance"] == 600.0
    assert hass.states.get("sensor.octavia_estimated_fuel_left").state == "14"
    assert hass.states.get("sensor.octavia_estimated_fuel_left").attributes["unit_of_measurement"] == "%"
    assert float(hass.states.get("sensor.octavia_days_to_refuel").state) == 1
    assert hass.states.get("sensor.octavia_next_refuel").state == "2026-11-24"
    assert hass.states.get("binary_sensor.octavia_refuel_soon").state == STATE_ON
    assert hass.states.get("binary_sensor.octavia_refuel_soon").attributes["percent_left"] == 14
    # Golf nema dovoljno tankiranja za procjenu.
    assert hass.states.get("sensor.golf_estimated_range").state == "unknown"
    assert hass.states.get("binary_sensor.golf_refuel_soon").state == STATE_OFF

    assert hass.states.get("binary_sensor.octavia_service_soon").state == STATE_OFF
    golf_service = hass.states.get("binary_sensor.golf_service_soon")
    assert golf_service.state == STATE_ON
    assert golf_service.attributes["remaining"] == 350.0
    assert golf_service.attributes["overdue"] is False
    assert float(hass.states.get("sensor.octavia_days_to_service").state) == 159

    assert float(hass.states.get("sensor.octavia_fuel_quantity_this_month").state) == octavia["this_month"]["fuel_quantity"]
    assert hass.states.get("sensor.octavia_fuel_quantity_this_month").attributes["unit_of_measurement"] == "L"
    assert float(hass.states.get("sensor.octavia_consumption_this_year").state) == 9.24
    assert float(hass.states.get("sensor.octavia_income_this_month").state) == 15.0
    assert float(hass.states.get("sensor.octavia_total_distance").state) == 50.0
    assert hass.states.get("sensor.octavia_total_trips").state == "1"
    assert hass.states.get("sensor.octavia_total_cost_this_month").attributes["toll"] == 12.4
    assert hass.states.get("sensor.golf_current_trip_started").state != "unknown"
    assert int(hass.states.get("sensor.golf_current_trip_duration").state) > 0
    assert hass.states.get("sensor.octavia_current_trip_duration").state == "0"


async def test_cheapest_fuel_and_location(hass, aioclient_mock, payload, entry):
    await _setup(hass, aioclient_mock, entry, payload)
    fuel = hass.states.get("sensor.octavia_cheapest_fuel_nearby")
    assert float(fuel.state) == 1.72
    assert fuel.attributes["unit_of_measurement"] == "EUR/L"
    assert fuel.attributes["station"] == "Zagreb-Planinska"
    assert fuel.attributes["near"] == "vehicle"
    assert hass.states.get("sensor.golf_cheapest_fuel_nearby").state == "unknown"

    tracker = hass.states.get("device_tracker.octavia_location")
    assert tracker.attributes["latitude"] == 45.815
    assert tracker.attributes["source"] == "parked"
    assert tracker.attributes["address"] == "Trg bana Jelačića, Zagreb"
    # Golf nema poznatu lokaciju.
    assert hass.states.get("device_tracker.golf_location").state == "unknown"
    # Koordinate doma (zaokružene) idu serveru.
    url = aioclient_mock.mock_calls[0][1]
    assert url.query["lat"] == f"{hass.config.latitude:.3f}"


async def test_location_not_shared(hass, aioclient_mock, payload, entry):
    payload["data"]["user"]["share_location"] = False
    payload["data"]["vehicles"][0]["location"] = None
    await _setup(hass, aioclient_mock, entry, payload)
    assert hass.states.get("device_tracker.octavia_location").state == STATE_UNAVAILABLE


async def test_account_sensors(hass, aioclient_mock, payload, entry):
    await _setup(hass, aioclient_mock, entry, payload)
    assert hass.states.get("sensor.tripaton_test_vozac_draft_reports").state == "2"
    assert hass.states.get("sensor.tripaton_test_vozac_reports_awaiting_approval").state == "1"
    assert hass.states.get("sensor.tripaton_test_vozac_unread_notifications").state == "3"
    allowance = hass.states.get("sensor.tripaton_test_vozac_mileage_allowance_this_month")
    assert float(allowance.state) == 20.0
    assert allowance.attributes["unit_of_measurement"] == "EUR"
    assert allowance.attributes["reimbursable_km"] == 50.0
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert "Tripaton Test Vozač" in {d.name for d in devices}


async def test_trophies(hass, aioclient_mock, payload, entry):
    await _setup(hass, aioclient_mock, entry, payload)
    summary = hass.states.get("sensor.tripaton_test_vozac_trophies_unlocked")
    assert summary.state == "2"
    assert summary.attributes["total"] == 3
    assert summary.attributes["latest"] == "Prva tona"
    assert summary.attributes["entity_picture"] == "https://tripaton.com/api/v1/ha/badge/medal/trophy.svg?on=1"
    assert len(summary.attributes["trophies"]) == 3
    first = hass.states.get("sensor.tripaton_test_vozac_trophy_first_kilometres")
    assert first.state == "100"
    assert first.attributes["unlocked"] is True
    assert first.attributes["title"] == "Prvi kilometri"
    assert first.attributes["entity_picture"].endswith("/api/v1/ha/badge/medal/route.svg?on=1")
    earth = hass.states.get("sensor.tripaton_test_vozac_trophy_around_the_world")
    assert earth.state == "27"
    assert earth.attributes["unlocked"] is False
    assert earth.attributes["entity_picture"].endswith("/medal/rocket_launch.svg")
    fills = hass.states.get("sensor.tripaton_test_vozac_achievement_fill_ups")
    assert fills.state == "5"
    assert fills.attributes["next"] == 500
    assert fills.attributes["entity_picture"].endswith("/ladder/local_gas_station.svg?level=5")
    # Postignuće koje integracija još ne zna: naziv sa servera.
    assert hass.states.get("sensor.tripaton_test_vozac_nova_ljestvica").state == "0"


async def test_older_server_without_new_fields(hass, aioclient_mock, payload, entry):
    """Stariji server: novi senzori su nepoznati, ništa ne puca."""
    for v in payload["data"]["vehicles"]:
        for k in ("fuel_forecast", "location", "fuel_nearby", "service_due", "odometer_at", "fuel_type"):
            v.pop(k, None)
        v["this_month"].pop("by_category", None)
    payload["data"]["user"] = {"id": 1, "name": "Test Vozač"}
    await _setup(hass, aioclient_mock, entry, payload)
    assert hass.states.get("sensor.octavia_estimated_range").state == "unknown"
    assert hass.states.get("binary_sensor.octavia_service_soon").state == STATE_OFF
    assert hass.states.get("sensor.tripaton_test_vozac_draft_reports") is None


async def test_home_location_option_off(hass, aioclient_mock, payload, entry):
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options={"send_home_location": False})
    aioclient_mock.get(ENDPOINT, json=payload)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert not aioclient_mock.mock_calls[0][1].query
