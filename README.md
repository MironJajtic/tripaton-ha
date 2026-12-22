# Tripaton for Home Assistant

[![Validate](https://github.com/MironJajtic/tripaton-ha/actions/workflows/validate.yml/badge.svg)](https://github.com/MironJajtic/tripaton-ha/actions/workflows/validate.yml)

Home Assistant integration for [Tripaton](https://tripaton.com), the app for business trips, mileage and vehicle costs. Every vehicle becomes a device with sensors for odometer, distance, expenses, fuel consumption, refuelling forecast, nearby fuel prices, service and deadlines, location and the trip in progress. The account is a device too (mileage allowance, reports, notifications, trophies). The integration only needs a *Home Assistant only* API token, which reads just the integration data and cannot change anything on the server.

## Install

[![Open your Home Assistant instance and open the Tripaton repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=MironJajtic&repository=tripaton-ha&category=integration)

1. Click the button above, or in Home Assistant open *Settings → Marketplace → Add from link* and enter `MironJajtic/tripaton-ha` (Home Assistant before 2026.11: *HACS → ⋮ → Custom repositories*, type *Integration*).
2. Download **Tripaton** and restart Home Assistant.
3. In Tripaton on the web open *Account → API tokens → New token* (right: *Home Assistant only*) and copy the token.
4. Add the integration with the button below (or *Settings → Devices & services → Add integration → Tripaton*) and paste the token.

[![Open your Home Assistant instance and start setting up the Tripaton integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=tripaton)

Manual install: copy `custom_components/tripaton` into `config/custom_components/` and restart Home Assistant.

Data refreshes every 5 minutes (*Configure* → 1-60 min). The same options let you turn off sending your home location (coordinates rounded to about 100 m, used for the cheapest station nearby). If you revoke the token, Home Assistant asks for a new one.

Vehicle location reaches Home Assistant only if you turn on *Account → API tokens → Home Assistant sees vehicle location* in Tripaton (web or Android). Without it the `device_tracker` is unavailable.

The integration icon and logo are in its `brand/` folder and show in Home Assistant 2026.3 or newer once the integration is installed.

All sensors and dashboard card examples are also in the Tripaton help, section Home Assistant (`#/help/ha`). Bugs and ideas: [issues](https://github.com/MironJajtic/tripaton-ha/issues).

## Entities (per vehicle)

| Entity | Description |
|---|---|
| Odometer, Odometer updated | last known reading (`total_increasing`, works in statistics) and when it was entered (diagnostic) |
| Distance / Business distance / Trips this month and this year | counters that reset at the start of the period |
| Total distance, Total trips | everything recorded in the app |
| Fuel cost, Fuel quantity, Total cost, Income this month and this year | in the base currency; monthly total cost has costs by type in its attributes |
| Total cost, Cost per distance | since the start; cost per km this year |
| Average consumption, Last consumption, Consumption this month and this year | in the vehicle unit (L/100 km, km/L, mpg...), full-to-full method |
| Last fuel price, Last refuel | price per litre and time |
| Last refuel quantity, amount and station, Last refuel full tank | as in the fuel log; price, note and time in the amount attributes |
| Distance since refuel | km since the last refuel (odometer now minus odometer at the refuel) |
| Lowest fuel price | lowest price per litre paid; date and station in attributes |
| Total fuel quantity, Total fuel cost, Total refuels | since the start |
| Fuel type | the vehicle fuel name; code in attributes |
| Estimated range, Estimated fuel left, Days to refuel, Next refuel | estimate from refuelling habits (usual interval, consumption, driving pace) |
| Refuel soon | binary sensor: 15 % of the usual range or 2 days left (like the reminder) |
| Cheapest fuel nearby | cheapest station for the vehicle fuel within 10 km (around the vehicle if it shares location, otherwise around home); station, address, coordinates, distance and average in attributes |
| Last trip distance, Last trip ended | km, destination and cost in attributes |
| Current trip distance, Current trip started, Current trip duration | while a trip is running (0 when not) |
| Next deadline | date of the nearest vehicle deadline (registration, insurance, vignette...); type, days left and all deadlines in attributes |
| Trip in progress | binary sensor (`moving`) with destination and start in attributes |
| Location | `device_tracker`: last GPS point of a drive or the end of the last trip, if sharing is on |
| Distance to service, Days to service, Next service date | from the last service with a reminder |
| Service soon | binary sensor (`problem`): 500 km or 14 days to service; `overdue` in attributes |
| Tank capacity | diagnostic, disabled by default |

## Entities (account)

| Entity | Description |
|---|---|
| Draft reports / Reports awaiting approval / Reports awaiting payment | number of reports per status |
| Unread notifications | the bell in the app |
| Mileage allowance this month and this year | estimate for private vehicles; km for the allowance in attributes |
| All business distance this month | all vehicles; private km in attributes |
| All expenses this month and this year | including expenses without a vehicle; income in attributes |
| Trophies unlocked | number unlocked; the picture is the last unlocked one, all trophies and achievements with pictures in attributes |
| Trophy ... (one per trophy) | progress in %; unlocked and when in attributes, medal picture (grey until unlocked) |
| Achievement ... (one per achievement) | level reached; next goal and progress in attributes, picture in the level colour |

## Examples

Notify when service is close:

```yaml
automation:
  - alias: Service in less than 1000 km
    triggers:
      - trigger: numeric_state
        entity_id: sensor.octavia_distance_to_service
        below: 1000
    actions:
      - action: notify.mobile_app_my_phone
        data:
          message: "Octavia: service in {{ states('sensor.octavia_distance_to_service') | int }} km"
```

Turn the heating to away when a trip starts:

```yaml
automation:
  - alias: Trip started
    triggers:
      - trigger: state
        entity_id: binary_sensor.octavia_trip_in_progress
        to: "on"
    actions:
      - action: climate.set_preset_mode
        target:
          entity_id: climate.living_room
        data:
          preset_mode: away
```

Monthly cost and distance graphs (*Statistics graph* card):

```yaml
type: statistics-graph
title: Octavia per month
period: month
stat_types: [change]
chart_type: bar
entities:
  - sensor.octavia_odometer
  - sensor.octavia_total_cost
```

Notify when it is time to refuel, with the cheapest station:

```yaml
automation:
  - alias: Refuel soon
    triggers:
      - trigger: state
        entity_id: binary_sensor.octavia_refuel_soon
        to: "on"
    actions:
      - action: notify.mobile_app_my_phone
        data:
          message: >
            About {{ states('sensor.octavia_estimated_range') | int }} km left.
            Cheapest: {{ state_attr('sensor.octavia_cheapest_fuel_nearby', 'station') }}
            ({{ states('sensor.octavia_cheapest_fuel_nearby') }} €/L)
```

Estimated fuel as a gauge:

```yaml
type: gauge
entity: sensor.octavia_estimated_fuel_left
min: 0
max: 100
severity:
  green: 40
  yellow: 15
  red: 0
```

Entity IDs depend on the Home Assistant language and the vehicle name. The examples above assume English and a vehicle called "Octavia".
