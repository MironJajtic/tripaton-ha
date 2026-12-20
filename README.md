# Tripaton for Home Assistant

[![Validate](https://github.com/MironJajtic/tripaton-ha/actions/workflows/validate.yml/badge.svg)](https://github.com/MironJajtic/tripaton-ha/actions/workflows/validate.yml)

Home Assistant integration for [Tripaton](https://tripaton.com), the app for business trips, mileage and vehicle costs. Every vehicle becomes a device with sensors for odometer, distance, expenses, fuel consumption, refuelling forecast, nearby fuel prices, service and deadlines, location and the trip in progress. The account is a device too (mileage allowance, reports, notifications, trophies). The integration only needs a read-only API token and cannot change anything on the server.

## Install

[![Open your Home Assistant instance and open the Tripaton repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=MironJajtic&repository=tripaton-ha&category=integration)

1. Click the button above, or in Home Assistant open *Settings → Marketplace → Add from link* and enter `MironJajtic/tripaton-ha` (Home Assistant before 2026.11: *HACS → ⋮ → Custom repositories*, type *Integration*).
2. Download **Tripaton** and restart Home Assistant.
3. In Tripaton on the web open *Account → API tokens → New token* (scope: read only, client: Home Assistant) and copy the token.
4. Add the integration with the button below (or *Settings → Devices & services → Add integration → Tripaton*), then enter the address you open Tripaton with (https://tripaton.com) and the token.

[![Open your Home Assistant instance and start setting up the Tripaton integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=tripaton)

Manual install: copy `custom_components/tripaton` into `config/custom_components/` and restart Home Assistant.

All sensors and dashboard card examples are also in the Tripaton help, section Home Assistant (`#/help/ha`). Bugs and ideas: [issues](https://github.com/MironJajtic/tripaton-ha/issues).

## Hrvatski

Prikazuje vozila iz aplikacije Tripaton kao uređaje u Home Assistantu, sa senzorima za brojilo, kilometre, troškove, potrošnju, procjenu tankiranja, cijene goriva, servis, rokove vozila, lokaciju i putovanje u tijeku. Račun je još jedan uređaj (loco naknada, izvještaji, obavijesti). Radi samo s pravom čitanja i ne može ništa mijenjati na serveru.

### Instalacija (Marketplace)

1. Gumb *Open in Marketplace* gore, ili u Home Assistantu *Postavke → Marketplace → Add from link* i upiši `MironJajtic/tripaton-ha` (Home Assistant prije 2026.11: *HACS → ⋮ → Custom repositories*, vrsta *Integration*).
2. Preuzmi **Tripaton** i ponovno pokreni Home Assistant.
3. U webu Tripatona otvori *Račun → API tokeni → Novi token* (pravo: samo čitanje, klijent: Home Assistant) i kopiraj token.
4. Gumb *Add integration to My* gore (ili *Postavke → Uređaji i usluge → Dodaj integraciju → Tripaton*), pa upiši adresu servera (https://tripaton.com) i token.

Ručno: kopiraj mapu `custom_components/tripaton` u `config/custom_components/` i ponovno pokreni HA.

Ikona i logo integracije su u mapi `brand/` (ikona aplikacije, logo za svijetlu i tamnu temu). Home Assistant ih prikazuje od verzije 2026.3; starije verzije pokazuju zamjensku ikonu.

Podaci se osvježavaju svakih 5 minuta (*Konfiguriraj* → 1-60 min). U istim opcijama isključuješ slanje lokacije doma (koordinate zaokružene na oko 100 m, za najjeftiniju postaju u blizini). Ako token opozoveš, HA traži novi.

Lokacija vozila ide u HA samo ako u Tripatonu uključiš *Račun → API tokeni → Home Assistant vidi lokaciju vozila* (web ili Android). Bez toga je `device_tracker` nedostupan.

### Prelazak sa starog naziva (troskovi_putovanja)

Do verzije 0.9.0 integracija se zvala `troskovi_putovanja`, a od 0.10.0 je `tripaton`. Home Assistant to vidi kao novu integraciju, pa staru treba ručno zamijeniti:

1. *Postavke → Uređaji i usluge → Tripaton → ⋮ → Izbriši* (briše stari unos s uređajima i entitetima).
2. Obriši mapu `config/custom_components/troskovi_putovanja` (ili u Marketplaceu/HACS-u ukloni stari repozitorij `MironJajtic/troskovi-putovanja` ili `MironJajtic/tripaton`).
3. Instaliraj novu verziju (Marketplace ili ručno, kao gore), ponovno pokreni HA i dodaj integraciju Tripaton s istim tokenom.

Ako staru integraciju izbrišeš prije dodavanja nove, entiteti dobiju iste ID-jeve (`sensor.<vozilo>_...`), pa automatizacije i kartice rade dalje, a povijest i statistike se nastavljaju jer su vezane uz ID entiteta. Ako neki entitet ipak dobije nastavak `_2`, preimenuj ga u postavkama entiteta.

### Entiteti (po vozilu)

| Entitet | Opis |
|---|---|
| Brojilo, Brojilo ažurirano | zadnje poznato stanje (`total_increasing`, radi u statistikama) i kad je upisano (dijagnostika) |
| Kilometri / Poslovni kilometri / Putovanja ovaj mjesec i ove godine | brojači koji se vraćaju na nulu početkom razdoblja |
| Ukupno kilometara, Ukupno putovanja | sve zabilježeno u aplikaciji |
| Gorivo, Gorivo natočeno, Troškovi, Prihodi ovaj mjesec i ove godine | u osnovnoj valuti; mjesečni troškovi imaju troškove po vrsti u atributima |
| Ukupni troškovi, Trošak po kilometru | od početka; cijena po km ove godine |
| Prosječna potrošnja, Zadnja potrošnja, Potrošnja ovaj mjesec i ove godine | u jedinici vozila (L/100 km, km/L, mpg…), metodom pun do punog |
| Zadnja cijena goriva, Zadnje tankiranje | cijena po litri i vrijeme |
| Količina, Iznos i Postaja zadnjeg tankiranja, Zadnje tankiranje do punog | kao u dnevniku goriva; cijena, opis i vrijeme u atributima iznosa |
| Prijeđeno od tankiranja | km od zadnjeg tankiranja (brojilo sada minus brojilo na tankiranju) |
| Najniža cijena goriva | najniža plaćena cijena po litri; datum i postaja u atributima |
| Ukupno natočeno, Ukupni trošak goriva, Ukupno tankiranja | od početka |
| Vrsta goriva | naziv goriva vozila; šifra u atributima |
| Procijenjeni domet, Procijenjeno gorivo u spremniku, Dana do tankiranja, Sljedeće tankiranje | procjena iz navika točenja (uobičajeni razmak, potrošnja, tempo vožnje) |
| Uskoro tankiranje | binarni senzor: ostalo 15 % uobičajenog dometa ili 2 dana (kao podsjetnik) |
| Najjeftinije gorivo u blizini | najjeftinija postaja za gorivo vozila u krugu 10 km (oko vozila ako dijeli lokaciju, inače oko doma); postaja, adresa, koordinate, udaljenost i prosjek u atributima |
| Zadnje putovanje, Kraj zadnjeg putovanja | km, odredište, trošak u atributima |
| Trenutno putovanje, Početak i Trajanje trenutnog putovanja | dok putovanje traje (0 kad ne traje) |
| Sljedeći rok | datum najbližeg roka vozila (registracija, osiguranje, vinjeta ...); vrsta, broj dana i svi rokovi u atributima |
| Putovanje u tijeku | binarni senzor (`moving`) s odredištem i početkom u atributima |
| Lokacija | `device_tracker`: zadnja GPS točka vožnje ili kraj zadnjeg putovanja, ako je dijeljenje uključeno |
| Do servisa, Dana do servisa, Datum servisa | iz zadnjeg servisa s podsjetnikom |
| Uskoro servis | binarni senzor (`problem`): 500 km ili 14 dana do servisa; `overdue` u atributima |
| Spremnik | dijagnostički, po zadanom isključen |

### Entiteti (račun)

| Entitet | Opis |
|---|---|
| Izvještaji u pripremi / čekaju odobrenje / čekaju isplatu | broj izvještaja po statusu |
| Nepročitane obavijesti | zvonce u aplikaciji |
| Loco naknada ovaj mjesec i ove godine | procjena za privatna vozila; km za naknadu u atributima |
| Svi poslovni kilometri ovaj mjesec | sva vozila; privatni km u atributima |
| Svi troškovi ovaj mjesec i ove godine | i troškovi bez vozila; prihodi u atributima |
| Otključani trofeji | broj otključanih; slika je zadnji otključani, svi trofeji i postignuća sa slikama u atributima |
| Trofej ... (jedan po trofeju) | napredak u %; otključan i kada u atributima, slika medalje (siva dok nije otključan) |
| Postignuće ... (jedan po postignuću) | dosegnuta razina; sljedeći cilj i napredak u atributima, slika u boji razine |

### Primjeri

Obavijest kad je servis blizu:

```yaml
automation:
  - alias: Servis za manje od 1000 km
    triggers:
      - trigger: numeric_state
        entity_id: sensor.octavia_do_servisa
        below: 1000
    actions:
      - action: notify.mobile_app_moj_mobitel
        data:
          message: "Octavia: servis za {{ states('sensor.octavia_do_servisa') | int }} km"
```

Kad krene putovanje, isključi grijanje doma:

```yaml
automation:
  - alias: Putovanje počelo
    triggers:
      - trigger: state
        entity_id: binary_sensor.octavia_putovanje_u_tijeku
        to: "on"
    actions:
      - action: climate.set_preset_mode
        target:
          entity_id: climate.dnevni_boravak
        data:
          preset_mode: away
```

Grafovi troškova i kilometara po mjesecu (kartica *Statistics graph*):

```yaml
type: statistics-graph
title: Octavia po mjesecima
period: month
stat_types: [change]
chart_type: bar
entities:
  - sensor.octavia_brojilo
  - sensor.octavia_ukupni_troskovi
```

Obavijest kad je vrijeme za tankiranje, s najjeftinijom postajom:

```yaml
automation:
  - alias: Uskoro tankiranje
    triggers:
      - trigger: state
        entity_id: binary_sensor.octavia_uskoro_tankiranje
        to: "on"
    actions:
      - action: notify.mobile_app_moj_mobitel
        data:
          message: >
            Još oko {{ states('sensor.octavia_procijenjeni_domet') | int }} km.
            Najjeftinije: {{ state_attr('sensor.octavia_najjeftinije_gorivo_u_blizini', 'station') }}
            ({{ states('sensor.octavia_najjeftinije_gorivo_u_blizini') }} €/L)
```

Procjena goriva kao kazaljka:

```yaml
type: gauge
entity: sensor.octavia_procijenjeno_gorivo_u_spremniku
min: 0
max: 100
severity:
  green: 40
  yellow: 15
  red: 0
```

ID-evi entiteta ovise o jeziku HA i nazivu vozila. Gornji primjeri pretpostavljaju hrvatski jezik i vozilo "Octavia". Svi senzori i još primjera kartica (za HA na engleskom) su u Pomoći Tripatona, odjeljak Home Assistant (`#/help/ha`).
