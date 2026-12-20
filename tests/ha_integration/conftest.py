"""Fixture za testove Home Assistant integracije."""

import json
from pathlib import Path

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.const import CONF_API_TOKEN, CONF_URL

from custom_components.tripaton.const import DOMAIN

URL = "https://putovanja.example.hr"
ENDPOINT = f"{URL}/api/v1/ha/vehicles"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
def payload() -> dict:
    """Stvarni odgovor servera (snimljen s lokalne instalacije)."""
    return json.loads((Path(__file__).parent / "fixtures" / "vehicles.json").read_text(encoding="utf-8"))


@pytest.fixture
def entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Test Vozač",
        data={CONF_URL: URL, CONF_API_TOKEN: "tp_test"},
        unique_id="putovanja.example.hr-1",
    )
