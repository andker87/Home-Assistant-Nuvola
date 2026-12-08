"""Test della configurazione dall'interfaccia di Home Assistant."""

from __future__ import annotations

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nuvola.api import (
    NuvolaApiError,
    NuvolaAuthError,
    NuvolaInvalidCredentials,
)
from custom_components.nuvola.const import CONF_STUDENT_IDS, DOMAIN

from .conftest import ENTRY_DATA, STUDENTS

USER_INPUT = {"username": " Genitore@Example.com ", "password": "segreta"}


@pytest.fixture(autouse=True)
def _no_setup(monkeypatch):
    """La creazione della voce non deve avviare davvero l'integrazione."""

    async def _ok(hass, entry):
        return True

    monkeypatch.setattr("custom_components.nuvola.async_setup_entry", _ok)


async def _start(hass: HomeAssistant, method: str = "password"):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == ["password", "spid"]
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": method}
    )


async def test_two_students_asks_which(hass: HomeAssistant, mock_api):
    result = await _start(hass)
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "students"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_STUDENT_IDS: ["101", "102"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Nuvola - Marco Rossi, Giulia Rossi"
    assert result["data"] == {
        "username": "Genitore@Example.com",
        "password": "segreta",
        CONF_STUDENT_IDS: [101, 102],
    }
    assert result["result"].unique_id == "genitore@example.com"


async def test_single_student_skips_selection(hass: HomeAssistant, mock_api):
    mock_api.get_students.return_value = STUDENTS[1:]

    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Nuvola - Giulia Rossi"
    assert result["data"][CONF_STUDENT_IDS] == [102]


async def test_empty_selection_is_rejected(hass: HomeAssistant, mock_api):
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_STUDENT_IDS: []}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "too_many_students"}


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (NuvolaInvalidCredentials("no"), "invalid_auth"),
        (NuvolaAuthError("pagina cambiata"), "login_failed"),
        (NuvolaApiError("rete"), "cannot_connect"),
        (RuntimeError("?"), "unknown"),
    ],
)
async def test_login_errors(hass: HomeAssistant, mock_api, error, expected):
    mock_api.login.side_effect = error

    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": expected}
    mock_api.close.assert_awaited()


async def test_no_students(hass: HomeAssistant, mock_api):
    mock_api.get_students.return_value = []

    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)

    assert result["errors"] == {"base": "no_students"}


async def test_same_account_twice_is_aborted(hass: HomeAssistant, mock_api):
    MockConfigEntry(
        domain=DOMAIN, data=ENTRY_DATA, unique_id="genitore@example.com", version=2
    ).add_to_hass(hass)

    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_save_board_documents(hass: HomeAssistant, mock_api):
    entry = MockConfigEntry(
        domain=DOMAIN, data=ENTRY_DATA, unique_id="genitore@example.com", version=2
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_STUDENT_IDS: ["101"], "board_documents": 80}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["board_documents"] == 80
    assert entry.data[CONF_STUDENT_IDS] == [101]


@pytest.mark.parametrize("documents", [10, 200])
async def test_options_board_documents_limits_accepted(hass: HomeAssistant, mock_api, documents):
    entry = MockConfigEntry(
        domain=DOMAIN, data=ENTRY_DATA, unique_id="genitore@example.com", version=2
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_STUDENT_IDS: ["101"], "board_documents": documents}
    )

    assert entry.options["board_documents"] == documents


@pytest.mark.parametrize("documents", [5, 201, 5000])
async def test_options_board_documents_out_of_range_rejected(
    hass: HomeAssistant, mock_api, documents
):
    entry = MockConfigEntry(
        domain=DOMAIN, data=ENTRY_DATA, unique_id="genitore@example.com", version=2
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    with pytest.raises(InvalidData):
        await hass.config_entries.options.async_configure(
            result["flow_id"], {CONF_STUDENT_IDS: ["101"], "board_documents": documents}
        )


async def test_options_save_homework_days(hass: HomeAssistant, mock_api):
    entry = MockConfigEntry(
        domain=DOMAIN, data=ENTRY_DATA, unique_id="genitore@example.com", version=2
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_STUDENT_IDS: ["101"], "homework_days": 60}
    )

    assert entry.options["homework_days"] == 60
    assert entry.options["board_documents"] == 25  # l'altra opzione resta al predefinito


@pytest.mark.parametrize("days", [13, 91, 500])
async def test_options_homework_days_out_of_range_rejected(hass: HomeAssistant, mock_api, days):
    entry = MockConfigEntry(
        domain=DOMAIN, data=ENTRY_DATA, unique_id="genitore@example.com", version=2
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    with pytest.raises(InvalidData):
        await hass.config_entries.options.async_configure(
            result["flow_id"], {CONF_STUDENT_IDS: ["101"], "homework_days": days}
        )


async def test_options_save_hidden_subjects(hass: HomeAssistant, mock_api):
    entry = MockConfigEntry(
        domain=DOMAIN, data=ENTRY_DATA, unique_id="genitore@example.com", version=2
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_STUDENT_IDS: ["101"], "hidden_subjects": ["  Servizio mensa ", ""]},
    )
    assert entry.options["hidden_subjects"] == ["Servizio mensa"]


async def test_password_is_hidden_while_typing(hass: HomeAssistant, mock_api):
    result = await _start(hass)
    field = result["data_schema"].schema["password"]
    assert field.config["type"] == "password"
