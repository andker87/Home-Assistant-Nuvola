"""Più novità nello stesso aggiornamento hanno orari diversi (con l'orologio vero)."""

from __future__ import annotations

from unittest.mock import AsyncMock

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nuvola.const import DOMAIN

from .conftest import ENTRY_DATA, _vote, votes_for


async def test_news_in_one_refresh_get_different_states(hass: HomeAssistant, mock_api):
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, unique_id="g@example.com", version=2)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entity_id = er.async_get(hass).async_get_entity_id("event", DOMAIN, "101_news")
    states: list[str] = []

    def record(event):
        if event.data["entity_id"] == entity_id and event.data["new_state"]:
            states.append(event.data["new_state"].state)

    hass.bus.async_listen("state_changed", record)
    mock_api.get_votes = AsyncMock(
        side_effect=lambda sid: [
            _vote("Arte", "10", "10", "2026-12-01"),
            _vote("Musica", "9", "9", "2026-12-01"),
            _vote("Scienze", "8", "8", "2026-12-01"),
            *votes_for(sid),
        ]
    )
    await entry.runtime_data.coordinators[101].async_refresh()
    await hass.async_block_till_done()

    # tre novità, tre stati diversi: un'automazione che guarda solo lo stato le vede tutte
    assert len(states) == 3
    assert len(set(states)) == 3
