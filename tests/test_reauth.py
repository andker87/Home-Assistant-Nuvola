"""Password scaduta: Home Assistant chiede di reinserirla invece di ritentare."""

from __future__ import annotations

import pytest
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nuvola.api import (
    NuvolaApiError,
    NuvolaAuthError,
    NuvolaInvalidCredentials,
)
from custom_components.nuvola.const import DOMAIN

from .conftest import ENTRY_DATA, TODAY


@pytest.fixture(autouse=True)
def _freeze_today(freezer):
    freezer.move_to(f"{TODAY} 08:00:00")


async def _setup(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, data=ENTRY_DATA, unique_id="genitore@example.com", version=2
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _reauth_flows(hass: HomeAssistant) -> list:
    return [
        flow
        for flow in hass.config_entries.flow.async_progress_by_handler(DOMAIN)
        if flow["context"]["source"] == SOURCE_REAUTH
    ]


async def test_rejected_password_at_startup_asks_for_new_one(hass: HomeAssistant, mock_api):
    mock_api.get_students.side_effect = NuvolaInvalidCredentials("rifiutata")

    entry = await _setup(hass)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert len(_reauth_flows(hass)) == 1


async def test_network_error_at_startup_retries_later(hass: HomeAssistant, mock_api):
    mock_api.get_students.side_effect = NuvolaApiError("rete")

    entry = await _setup(hass)

    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert _reauth_flows(hass) == []


async def test_password_expiring_while_running_asks_for_new_one(hass: HomeAssistant, mock_api):
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.LOADED

    mock_api.get_votes.side_effect = NuvolaInvalidCredentials("scaduta")
    coordinator = next(iter(entry.runtime_data.coordinators.values()))
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert len(_reauth_flows(hass)) == 1


async def test_reauth_updates_password_and_reloads(hass: HomeAssistant, mock_api):
    entry = await _setup(hass)

    result = await entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert result["description_placeholders"]["username"] == "genitore@example.com"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"password": "nuova-password"}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data["password"] == "nuova-password"
    assert entry.data["username"] == "genitore@example.com"
    assert entry.state is ConfigEntryState.LOADED


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (NuvolaInvalidCredentials("no"), "invalid_auth"),
        (NuvolaAuthError("pagina cambiata"), "login_failed"),
        (NuvolaApiError("rete"), "cannot_connect"),
    ],
)
async def test_reauth_errors_keep_old_password(hass: HomeAssistant, mock_api, error, expected):
    entry = await _setup(hass)
    result = await entry.start_reauth_flow(hass)

    mock_api.login.side_effect = error
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"password": "sbagliata"}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": expected}
    assert entry.data["password"] == "segreta"


async def test_new_password_is_hidden_while_typing(hass: HomeAssistant, mock_api):
    entry = await _setup(hass)
    result = await entry.start_reauth_flow(hass)
    assert result["data_schema"].schema["password"].config["type"] == "password"
