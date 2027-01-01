"""Novità: il tracker, il sensore dei compiti assegnati oggi e le entità evento."""

from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import AsyncMock

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nuvola.api import NuvolaApiError
from custom_components.nuvola.const import DOMAIN
from custom_components.nuvola.novita import NewsTracker

from .conftest import (
    ENTRY_DATA,
    TODAY,
    _note,
    _vote,
    homework_range,
    report_documents_for,
    votes_for,
)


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


def _entity(hass: HomeAssistant, platform: str, unique_id: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(platform, DOMAIN, unique_id)
    assert entity_id, f"entità {platform} {unique_id} non creata"
    return entity_id


async def _refresh(hass, entry, freezer, student_id: int = 101) -> None:
    # l'ora è congelata: serve far avanzare l'orologio, come nella realtà
    freezer.tick(timedelta(minutes=30))
    await entry.runtime_data.coordinators[student_id].async_refresh()
    await hass.async_block_till_done()


# --- tracker --------------------------------------------------------------------


async def test_tracker_first_call_is_baseline(hass: HomeAssistant, hass_storage):
    tracker = NewsTracker(hass, "abc")
    await tracker.async_load()
    assert tracker.new("s1", "votes", ["a", "b"]) == []
    assert tracker.new("s1", "votes", ["a", "b"]) == []
    assert tracker.new("s1", "votes", ["c", "a", "b"]) == [0]


async def test_tracker_has_baseline(hass: HomeAssistant, hass_storage):
    tracker = NewsTracker(hass, "abc")
    await tracker.async_load()
    assert not tracker.has_baseline("family", "documents")

    # anche un primo confronto vuoto è un riferimento
    tracker.new("family", "documents", [])
    assert tracker.has_baseline("family", "documents")
    assert not tracker.has_baseline("101", "documents")


async def test_tracker_counts_duplicates_and_remembers_vanished(hass: HomeAssistant, hass_storage):
    tracker = NewsTracker(hass, "abc")
    await tracker.async_load()
    tracker.new("s1", "votes", ["a"])
    assert tracker.new("s1", "votes", ["a", "a"]) == [1]
    # "a" sparisce per un errore di Nuvola e torna: non è una novità
    assert tracker.new("s1", "votes", []) == []
    assert tracker.new("s1", "votes", ["a", "a"]) == []


async def test_tracker_scopes_are_independent(hass: HomeAssistant, hass_storage):
    tracker = NewsTracker(hass, "abc")
    await tracker.async_load()
    tracker.new("s1", "votes", ["a"])
    # un altro figlio o un altro tipo ha il proprio riferimento
    assert tracker.new("s2", "votes", ["a", "b"]) == []
    assert tracker.new("s1", "homework", ["a", "b"]) == []


async def test_tracker_prunes_old_keys(hass: HomeAssistant, hass_storage):
    tracker = NewsTracker(hass, "abc")
    await tracker.async_load()
    tracker.new("s1", "homework30", ["2026-01-01|x", "2026-12-01|y"])
    tracker.new("s1", "homework30", ["2026-12-01|y"], prune_before="2026-10-01")
    assert tracker._seen["s1:homework30"] == {"2026-12-01|y": 1}


async def test_tracker_persists(hass: HomeAssistant, hass_storage):
    tracker = NewsTracker(hass, "abc")
    await tracker.async_load()
    tracker.new("s1", "votes", ["a"])
    await tracker.async_save()
    assert hass_storage[f"{DOMAIN}.abc.seen"]["data"] == {"s1:votes": {"a": 1}}

    again = NewsTracker(hass, "abc")
    await again.async_load()
    assert again.new("s1", "votes", ["a", "b"]) == [1]


# --- compiti assegnati oggi -----------------------------------------------------


async def test_homework_assigned_today_sensor(hass: HomeAssistant, mock_api):
    def assigned_today(student_id, start, end):
        items = homework_range(student_id, start, end)
        return [
            {**item, "dataAssegnazione": f"{TODAY}T00:00:00+01:00"}
            if student_id == 101 and item["materia"] == "Matematica"
            else item
            for item in items
        ]

    mock_api.get_homework_range = AsyncMock(side_effect=assigned_today)
    await _setup(hass)

    marco = hass.states.get(_entity(hass, "sensor", "101_homework_assigned_today"))
    giulia = hass.states.get(_entity(hass, "sensor", "102_homework_assigned_today"))
    assert marco.state == "1"
    assert marco.attributes["elenco"][0]["assegnato_il"] == TODAY
    assert giulia.state == "0"


# --- eventi ---------------------------------------------------------------------


async def test_no_events_on_first_setup(hass: HomeAssistant, mock_api):
    await _setup(hass)
    state = hass.states.get(_entity(hass, "event", "101_news"))
    assert state.state == "unknown"
    # gli identificativi che usano gli esempi di automazione
    assert state.entity_id == "event.nuvola_marco_rossi_novita"
    assert state.attributes["event_types"] == [
        "nuovo_voto",
        "nuovo_compito",
        "nuovo_evento",
        "nuova_nota",
        "nuovo_documento_scrutinio",
    ]
    family = hass.states.get(_entity(hass, "event", f"{_first_entry_id(hass)}_family_news"))
    assert family.state == "unknown"
    assert family.entity_id == "event.nuvola_famiglia_novita_bacheche"


def _first_entry_id(hass: HomeAssistant) -> str:
    return hass.config_entries.async_entries(DOMAIN)[0].entry_id


async def test_new_vote_fires_event_once(hass: HomeAssistant, freezer, mock_api):
    entry = await _setup(hass)
    entity_id = _entity(hass, "event", "101_news")

    mock_api.get_votes = AsyncMock(
        side_effect=lambda sid: [_vote("Arte", "10", "10", "2026-12-01"), *votes_for(sid)]
    )
    await _refresh(hass, entry, freezer)

    state = hass.states.get(entity_id)
    assert state.attributes["event_type"] == "nuovo_voto"
    assert state.attributes["materia"] == "Arte"
    assert state.attributes["valutazione"] == "10"
    fired_at = state.state

    # nessun altro cambiamento: non scatta di nuovo
    await _refresh(hass, entry, freezer)
    assert hass.states.get(entity_id).state == fired_at


async def test_new_homework_and_event_fire(hass: HomeAssistant, freezer, mock_api):
    entry = await _setup(hass)
    entity_id = _entity(hass, "event", "101_news")
    seen: list[str] = []

    def record(event):
        seen.append(event.data["new_state"].attributes.get("event_type"))

    hass.bus.async_listen("state_changed", record)

    def more_homework(student_id, start, end):
        items = homework_range(student_id, start, end)
        extra = [
            {**item, "materia": "Musica", "dataAssegnazione": f"{TODAY}T00:00:00+01:00"}
            for item in items
            if student_id == 101 and item["materia"] == "Matematica"
        ]
        return items + extra

    mock_api.get_homework_range = AsyncMock(side_effect=more_homework)
    await _refresh(hass, entry, freezer)
    state = hass.states.get(entity_id)
    assert state.attributes["event_type"] == "nuovo_compito"
    assert state.attributes["testo"] == "Compiti di Musica per martedì 01/12"


async def test_failed_refresh_does_not_refire(hass: HomeAssistant, freezer, mock_api):
    entry = await _setup(hass)
    entity_id = _entity(hass, "event", "101_news")

    mock_api.get_votes = AsyncMock(
        side_effect=lambda sid: [_vote("Arte", "10", "10", "2026-12-01"), *votes_for(sid)]
    )
    await _refresh(hass, entry, freezer)
    fired_at = hass.states.get(entity_id).state

    # un aggiornamento fallito ripresenta gli stessi dati: niente doppioni
    mock_api.get_students = AsyncMock(side_effect=NuvolaApiError("giù"))
    await _refresh(hass, entry, freezer)
    assert hass.states.get(entity_id).state == fired_at


async def test_restart_does_not_refire(hass: HomeAssistant, freezer, mock_api, hass_storage):
    entry = await _setup(hass)
    mock_api.get_votes = AsyncMock(
        side_effect=lambda sid: [_vote("Arte", "10", "10", "2026-12-01"), *votes_for(sid)]
    )
    await _refresh(hass, entry, freezer)
    entity_id = _entity(hass, "event", "101_news")
    fired_at = hass.states.get(entity_id).state

    freezer.tick(timedelta(minutes=30))
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    # dopo un riavvio il voto già segnalato non scatta di nuovo (resta l'ultimo evento)
    assert hass.states.get(entity_id).state == fired_at


async def test_changed_horizon_does_not_flood(hass: HomeAssistant, mock_api):
    entry = await _setup(hass)

    def far_homework(student_id, start, end):
        items = homework_range(student_id, start, end)
        far = [
            {**item, "materia": "Arte", "dataConsegna": "2027-01-10T00:00:00+01:00"}
            for item in items
            if student_id == 101 and item["materia"] == "Matematica" and start > date(2026, 12, 20)
        ]
        return items + far

    mock_api.get_homework_range = AsyncMock(side_effect=far_homework)
    hass.config_entries.async_update_entry(entry, options={"homework_days": 60})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(_entity(hass, "event", "101_news")).state == "unknown"


async def test_new_document_fires_family_event(hass: HomeAssistant, freezer, mock_api):
    from .conftest import board_documents, documents_page

    entry = await _setup(hass)
    entity_id = _entity(hass, "event", f"{entry.entry_id}_family_news")

    extra = {**board_documents()[0], "id": 9999, "titolo": "Gita al museo"}

    def with_new(student_id, board_id, limit, offset=0):
        return documents_page(
            student_id, board_id, limit, offset, documents=[extra, *board_documents()]
        )

    mock_api.get_board_documents = AsyncMock(side_effect=with_new)
    freezer.tick(timedelta(minutes=30))
    await entry.runtime_data.family.async_refresh()
    await hass.async_block_till_done()

    state = hass.states.get(entity_id)
    assert state.attributes["event_type"] == "nuovo_documento"


# --- note e documenti di scrutinio ------------------------------------------------


async def test_new_note_fires_event(hass: HomeAssistant, freezer, mock_api):
    entry = await _setup(hass)
    entity_id = _entity(hass, "event", "101_news")

    mock_api.get_notes = AsyncMock(
        return_value=[
            _note(7, "2026-12-01", "Nota disciplinare", "Storia", "Verdi", "Disturba la lezione")
        ]
    )
    await _refresh(hass, entry, freezer)

    state = hass.states.get(entity_id)
    assert state.attributes["event_type"] == "nuova_nota"
    assert state.attributes["testo"] == "Nota disciplinare di Storia"
    assert state.attributes["descrizione"] == "Disturba la lezione"
    assert state.attributes["data"] == "2026-12-01"

    notes = hass.states.get(_entity(hass, "sensor", "101_notes_count"))
    assert notes.state == "1"
    assert notes.attributes["elenco"][0]["docente"] == "Verdi"


async def test_new_report_document_fires_event(hass: HomeAssistant, freezer, mock_api):
    entry = await _setup(hass)
    entity_id = _entity(hass, "event", "101_news")

    sensor = hass.states.get(_entity(hass, "sensor", "101_report_documents"))
    assert sensor.state == "1"
    assert sensor.attributes["elenco"][0]["titolo"] == "Pagella"
    assert sensor.attributes["elenco"][0]["gruppo"] == "1° QUADRIMESTRE"

    def with_new(student_id):
        groups = report_documents_for(student_id)
        if groups:
            groups[0]["documenti"].append({"id": 1600, "nome": "Certificazione competenze"})
        return groups

    mock_api.get_report_documents = AsyncMock(side_effect=with_new)
    await _refresh(hass, entry, freezer)

    state = hass.states.get(entity_id)
    assert state.attributes["event_type"] == "nuovo_documento_scrutinio"
    assert state.attributes["testo"] == "Certificazione competenze"
    assert hass.states.get(_entity(hass, "sensor", "101_report_documents")).state == "2"


async def test_report_documents_error_keeps_list_and_does_not_flood(
    hass: HomeAssistant, freezer, mock_api
):
    # al primo avvio Nuvola non risponde: nessun riferimento vuoto
    mock_api.get_report_documents = AsyncMock(side_effect=NuvolaApiError("giù"))
    entry = await _setup(hass)
    entity_id = _entity(hass, "event", "101_news")
    sensor_id = _entity(hass, "sensor", "101_report_documents")
    assert hass.states.get(sensor_id).state == "0"

    # quando risponde, i documenti che c'erano già non sono novità
    mock_api.get_report_documents = AsyncMock(side_effect=report_documents_for)
    await _refresh(hass, entry, freezer)
    assert hass.states.get(entity_id).state == "unknown"
    assert hass.states.get(sensor_id).state == "1"

    # un errore passeggero lascia l'elenco di prima
    mock_api.get_report_documents = AsyncMock(side_effect=NuvolaApiError("giù"))
    await _refresh(hass, entry, freezer)
    assert hass.states.get(sensor_id).state == "1"
    assert hass.states.get(entity_id).state == "unknown"


async def test_remove_entry_deletes_store(hass: HomeAssistant, mock_api, hass_storage):
    entry = await _setup(hass)
    key = f"{DOMAIN}.{entry.entry_id}.seen"
    assert key in hass_storage
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage


async def test_corrected_vote_description_is_not_news(hass: HomeAssistant, freezer, mock_api):
    entry = await _setup(hass)
    entity_id = _entity(hass, "event", "101_news")

    mock_api.get_votes = AsyncMock(
        side_effect=lambda sid: [
            {**vote, "descrizione": "Testo corretto"} for vote in votes_for(sid)
        ]
    )
    await _refresh(hass, entry, freezer)
    assert hass.states.get(entity_id).state == "unknown"


async def test_several_news_in_one_refresh_are_all_published(
    hass: HomeAssistant, freezer, mock_api
):
    entry = await _setup(hass)
    entity_id = _entity(hass, "event", "101_news")
    published: list[str] = []

    def record(event):
        if event.data["entity_id"] == entity_id and event.data["new_state"]:
            published.append(event.data["new_state"].attributes.get("event_type"))

    hass.bus.async_listen("state_changed", record)

    def more_homework(student_id, start, end):
        items = homework_range(student_id, start, end)
        extra = [
            {**item, "materia": "Musica", "dataAssegnazione": f"{TODAY}T00:00:00+01:00"}
            for item in items
            if student_id == 101 and item["materia"] == "Matematica"
        ]
        return items + extra

    mock_api.get_votes = AsyncMock(
        side_effect=lambda sid: [
            _vote("Arte", "10", "10", "2026-12-01"),
            _vote("Musica", "9", "9", "2026-12-01"),
            *votes_for(sid),
        ]
    )
    mock_api.get_homework_range = AsyncMock(side_effect=more_homework)
    await _refresh(hass, entry, freezer)

    # due voti e un compito nello stesso aggiornamento: tutti e tre pubblicati, non solo
    # l'ultimo (l'ordine delle scritture può variare tra versioni di Home Assistant)
    assert sorted(published) == ["nuovo_compito", "nuovo_voto", "nuovo_voto"]
