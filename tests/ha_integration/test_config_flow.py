"""Config flow: dodavanje računa, greške, ponovna prijava, opcije."""

from unittest.mock import patch

import aiohttp

from homeassistant import config_entries
from homeassistant.const import CONF_API_TOKEN, CONF_URL
from homeassistant.data_entry_flow import FlowResultType

from custom_components.tripaton.const import CONF_SCAN_INTERVAL, DOMAIN

from .conftest import ENDPOINT, URL


async def _start(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    return result


async def test_user_flow(hass, aioclient_mock, payload):
    aioclient_mock.get(ENDPOINT, json=payload)
    result = await _start(hass)
    with patch("custom_components.tripaton.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_URL: " putovanja.example.hr/ ", CONF_API_TOKEN: " tp_test "}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == payload["data"]["user"]["name"]
    assert result["data"] == {CONF_URL: URL, CONF_API_TOKEN: "tp_test"}
    assert result["result"].unique_id == f"putovanja.example.hr-{payload['data']['user']['id']}"
    assert aioclient_mock.mock_calls[0][3]["Authorization"] == "Bearer tp_test"


async def test_invalid_auth(hass, aioclient_mock):
    aioclient_mock.get(ENDPOINT, status=401)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_URL: URL, CONF_API_TOKEN: "tp_kriv"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_cannot_connect(hass, aioclient_mock):
    aioclient_mock.get(ENDPOINT, exc=aiohttp.ClientError())
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_URL: URL, CONF_API_TOKEN: "tp_test"})
    assert result["errors"] == {"base": "cannot_connect"}


async def test_server_error(hass, aioclient_mock):
    aioclient_mock.get(ENDPOINT, status=500)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_URL: URL, CONF_API_TOKEN: "tp_test"})
    assert result["errors"] == {"base": "cannot_connect"}


async def test_already_configured(hass, aioclient_mock, payload, entry):
    entry.add_to_hass(hass)
    aioclient_mock.get(ENDPOINT, json=payload)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_URL: URL, CONF_API_TOKEN: "tp_drugi"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth(hass, aioclient_mock, payload, entry):
    entry.add_to_hass(hass)
    aioclient_mock.get(ENDPOINT, json=payload)
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    with patch("custom_components.tripaton.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_TOKEN: "tp_novi"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_API_TOKEN] == "tp_novi"


async def test_options(hass, aioclient_mock, payload, entry):
    aioclient_mock.get(ENDPOINT, json=payload)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(result["flow_id"], {CONF_SCAN_INTERVAL: 1})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options[CONF_SCAN_INTERVAL] == 1
    assert entry.options["send_home_location"] is True
    assert entry.runtime_data.update_interval.total_seconds() == 60


def test_normalize_url() -> None:
    """Adresa iz preglednika ili API-ja svodi se na adresu servera."""
    from custom_components.tripaton.config_flow import _normalize

    assert _normalize("tripaton.com") == "https://tripaton.com"
    assert _normalize(" https://tripaton.com/api/v1/ ") == "https://tripaton.com"
    assert _normalize("https://tripaton.com/#/home") == "https://tripaton.com"
    assert _normalize("http://192.168.1.5:8080/api") == "http://192.168.1.5:8080"
