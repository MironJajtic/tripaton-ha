# Tripaton za Home Assistant - pravila

- Javni repozitorij: ovdje nikad tokeni, adrese privatnih servera ni osobni podaci (testni podaci su izmišljeni).
- Server, web i Android su u privatnom repozitoriju `MironJajtic/tripaton`; API koji integracija čita je `/api/v1/ha/*`.
- Tekstovi i poruke commitova: samo kratka crtica `-`, nikad duga ni srednja.
- Svaka izmjena koju korisnik vidi: nova `version` u `custom_components/tripaton/manifest.json`, pa oznaka `vX.Y.Z` (workflow Release napravi GitHub release koji Marketplace (HACS) nudi).
- Testovi lokalno: `pip install pytest-homeassistant-custom-component==0.13.316 && pytest -q`.
