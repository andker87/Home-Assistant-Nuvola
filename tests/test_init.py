"""Test di avvio completo dell'integrazione con due studenti."""

from __future__ import annotations

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nuvola.const import CONF_STUDENT_IDS, DOMAIN

from .conftest import ENTRY_DATA, TODAY


@pytest.fixture(autouse=True)
def _freeze_today(freezer):
    freezer.move_to(f"{TODAY} 08:00:00")


def _entity_id(hass: HomeAssistant, platform: str, unique_id: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(platform, DOMAIN, unique_id)
    assert entity_id, f"entità {platform} {unique_id} non creata"
    return entity_id


async def _setup(hass: HomeAssistant, data=ENTRY_DATA) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, data=data, unique_id="genitore@example.com", version=2)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_homework_entities_per_student(hass: HomeAssistant, mock_api):
    entry = await _setup(hass)
    assert entry.state is ConfigEntryState.LOADED

    marco_today = hass.states.get(_entity_id(hass, "sensor", "101_homework_today"))
    marco_next = hass.states.get(_entity_id(hass, "sensor", "101_homework_next_days"))
    giulia_today = hass.states.get(_entity_id(hass, "sensor", "102_homework_today"))
    giulia_next = hass.states.get(_entity_id(hass, "sensor", "102_homework_next_days"))

    assert marco_today.state == "2"
    assert marco_next.state == "3"
    assert giulia_today.state == "0"
    assert giulia_next.state == "1"
    assert giulia_next.attributes["elenco"] == [
        {
            "data": "2026-12-02",
            "materia": "Storia",
            "descrizione": "Ripassare i Romani",
            "docente": "Gialli",
        }
    ]

    assert hass.states.get(_entity_id(hass, "binary_sensor", "101_homework_today")).state == "on"
    assert hass.states.get(_entity_id(hass, "binary_sensor", "102_homework_today")).state == "off"
    assert hass.states.get(_entity_id(hass, "calendar", "101_calendar")) is not None


async def test_unload_closes_session(hass: HomeAssistant, mock_api):
    entry = await _setup(hass)

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    mock_api.close.assert_awaited()


async def test_student_no_longer_in_account_is_dropped(hass: HomeAssistant, mock_api):
    entry = await _setup(hass, {**ENTRY_DATA, CONF_STUDENT_IDS: [101, 999]})

    assert entry.state is ConfigEntryState.LOADED
    assert entry.data[CONF_STUDENT_IDS] == [101]


async def test_no_available_student_retries_later(hass: HomeAssistant, mock_api):
    entry = await _setup(hass, {**ENTRY_DATA, CONF_STUDENT_IDS: [999]})

    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_refresh_service(hass: HomeAssistant, mock_api):
    await _setup(hass)
    calls = mock_api.get_students.await_count

    await hass.services.async_call(DOMAIN, "refresh", blocking=True)
    await hass.async_block_till_done()

    assert mock_api.get_students.await_count > calls
