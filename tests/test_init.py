"""Test di avvio completo dell'integrazione con due studenti."""

from __future__ import annotations

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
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
    # "Compiti oggi" elenca solo i compiti di oggi
    assert [c["materia"] for c in marco_today.attributes["elenco"]] == ["Matematica", "Italiano"]
    assert marco_today.attributes["elenco"][0]["descrizione"] == (
        "Pag. 12 es. 1-5\nRipassare le tabelline"
    )
    assert giulia_next.attributes["elenco"] == [
        {
            "data": "2026-12-02",
            "materia": "Storia",
            "descrizione": "Ripassare i Romani",
            "docente": "Gialli",
            "assegnato_il": "2026-11-28",
            "allegati": 0,
        }
    ]

    marco_bin = hass.states.get(_entity_id(hass, "binary_sensor", "101_homework_today"))
    assert marco_bin.state == "on"
    assert len(marco_bin.attributes["compiti"]) == 2
    assert hass.states.get(_entity_id(hass, "binary_sensor", "102_homework_today")).state == "off"


async def test_today_follows_home_assistant_timezone(hass: HomeAssistant, mock_api, freezer):
    """Alle 00:30 in Italia è già il giorno dopo, anche se in UTC no."""
    await hass.config.async_set_time_zone("Europe/Rome")
    freezer.move_to("2026-11-30 23:30:00+00:00")
    await _setup(hass)

    marco_today = hass.states.get(_entity_id(hass, "sensor", "101_homework_today"))
    assert marco_today.state == "2"


async def test_device_named_after_student(hass: HomeAssistant, mock_api):
    await _setup(hass)
    devices = dr.async_get(hass)

    marco = devices.async_get_device(identifiers={(DOMAIN, "101")})
    giulia = devices.async_get_device(identifiers={(DOMAIN, "102")})
    assert marco.name == "Nuvola - Marco Rossi"
    assert giulia.name == "Nuvola - Giulia Rossi"
    assert _entity_id(hass, "sensor", "101_homework_today") == (
        "sensor.nuvola_marco_rossi_compiti_oggi"
    )


async def test_votes_entities(hass: HomeAssistant, mock_api):
    await _setup(hass)

    last = hass.states.get(_entity_id(hass, "sensor", "101_last_vote"))
    assert last.state == "7½"
    assert last.attributes["materia"] == "Italiano"
    assert last.attributes["tipo"] == "ORALE"
    assert hass.states.get(_entity_id(hass, "sensor", "101_average")).state == "7.5"

    # Giulia è alla primaria: niente sensore "Media", ultimo voto con materia
    registry = er.async_get(hass)
    assert registry.async_get_entity_id("sensor", DOMAIN, "102_average") is None
    giulia_last = hass.states.get(_entity_id(hass, "sensor", "102_last_vote"))
    assert giulia_last.state == "Intermedio"
    assert giulia_last.attributes["materia"] == "GEOGRAFIA"
    assert len(giulia_last.attributes["voti_ultimo_giorno"]) == 2


async def test_average_appears_with_first_numeric_vote(hass: HomeAssistant, mock_api):
    """Senza voti nessun sensore "Media": compare al primo voto che fa media."""
    from .conftest import votes_for

    mock_api.get_votes.side_effect = lambda student_id: (
        [] if student_id == 101 else votes_for(student_id)
    )
    entry = await _setup(hass)
    registry = er.async_get(hass)
    assert registry.async_get_entity_id("sensor", DOMAIN, "101_average") is None

    # arriva un giudizio della primaria: ancora niente media
    mock_api.get_votes.side_effect = lambda student_id: votes_for(102)
    coordinator = entry.runtime_data.coordinators[101]
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert registry.async_get_entity_id("sensor", DOMAIN, "101_average") is None

    # arriva un voto numerico: il sensore viene creato senza riavviare
    mock_api.get_votes.side_effect = votes_for
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(_entity_id(hass, "sensor", "101_average")).state == "7.5"

    # aggiornamenti successivi non lo duplicano
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert (
        len(
            [
                e
                for e in er.async_entries_for_config_entry(registry, entry.entry_id)
                if e.unique_id == "101_average"
            ]
        )
        == 1
    )


async def test_no_repeated_attributes_and_diagnostic_timestamp(hass: HomeAssistant, mock_api):
    await _setup(hass)

    absences = hass.states.get(_entity_id(hass, "sensor", "101_absence_count"))
    assert "ultimo_aggiornamento" not in absences.attributes
    assert "studente" not in absences.attributes

    updated_id = _entity_id(hass, "sensor", "101_last_update")
    assert er.async_get(hass).async_get(updated_id).entity_category is EntityCategory.DIAGNOSTIC
    assert hass.states.get(updated_id).state.startswith("2026-12-01T")


async def test_calendar_all_day_events(hass: HomeAssistant, mock_api):
    await _setup(hass)
    calendar_id = _entity_id(hass, "calendar", "101_calendar")

    result = await hass.services.async_call(
        "calendar",
        "get_events",
        {"start_date_time": "2026-12-01 00:00:00", "end_date_time": "2026-12-03 00:00:00"},
        target={"entity_id": calendar_id},
        blocking=True,
        return_response=True,
    )
    events = result[calendar_id]["events"]

    assert [(e["start"], e["end"], e["summary"]) for e in events] == [
        ("2026-12-01", "2026-12-02", "Compiti: Italiano"),
        ("2026-12-01", "2026-12-02", "Compiti: Matematica"),
        ("2026-12-02", "2026-12-03", "Compiti: Inglese"),
    ]
    matematica = events[1]
    assert matematica["description"] == (
        "Pag. 12 es. 1-5\nRipassare le tabelline\n\nDocente: Bianchi"
        "\n\nAssegnato il 28/11/2026\n\nAllegati: 1 (vedi Nuvola)"
    )
    assert "location" not in matematica


async def test_lesson_sensors(hass: HomeAssistant, mock_api):
    await _setup(hass)

    today = hass.states.get(_entity_id(hass, "sensor", "101_lessons_today"))
    recent = hass.states.get(_entity_id(hass, "sensor", "101_lessons_recent"))
    giulia = hass.states.get(_entity_id(hass, "sensor", "102_lessons_today"))

    assert today.state == "3"
    assert [x["materia"] for x in today.attributes["elenco"]] == [
        "MATEMATICA",
        "ITALIANO",
        "INGLESE",
    ]
    assert recent.state == "4"
    assert recent.attributes["elenco"][-1]["materia"] == "STORIA"
    assert giulia.state == "0"
    assert giulia.attributes["elenco"] == []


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


def _family_state(hass: HomeAssistant, entry: MockConfigEntry, key: str):
    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_family_{key}"
    )
    return hass.states.get(entity_id) if entity_id else None


async def test_family_device_and_board_sensors(hass: HomeAssistant, mock_api):
    entry = await _setup(hass)

    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, f"family_{entry.entry_id}")})
    assert device.name == "Nuvola - Famiglia"

    unread = _family_state(hass, entry, "board_unread")
    assert unread.state == "2"  # 30 e 27; la 28 è archiviata
    assert [d["id"] for d in unread.attributes["elenco"]] == [30, 27]

    adhesions = _family_state(hass, entry, "board_adhesions")
    assert adhesions.state == "1"  # solo la 29: la 28 è archiviata e le altre scadute
    assert adhesions.attributes["elenco"][0]["scadenza_adesione"] == "2026-12-10"

    documents = _family_state(hass, entry, "board_documents")
    assert documents.state == "4"
    assert documents.attributes["bacheche"] == ["Bacheca tutori"]
    assert len(documents.attributes["elenco"]) == 4


async def test_no_family_sensors_without_boards(hass: HomeAssistant, mock_api):
    mock_api.get_boards.return_value = []
    entry = await _setup(hass)

    assert entry.state is ConfigEntryState.LOADED
    assert _family_state(hass, entry, "board_unread") is None
    assert (
        dr.async_get(hass).async_get_device(identifiers={(DOMAIN, f"family_{entry.entry_id}")})
        is None
    )


async def test_board_failure_does_not_break_students(hass: HomeAssistant, mock_api):
    from custom_components.nuvola.api import NuvolaApiError

    mock_api.get_boards.side_effect = NuvolaApiError("non disponibile")
    entry = await _setup(hass)

    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(_entity_id(hass, "sensor", "101_homework_today")) is not None


async def test_board_sensors_appear_when_board_shows_up_later(hass: HomeAssistant, mock_api):
    mock_api.get_boards.return_value = []
    entry = await _setup(hass)
    assert _family_state(hass, entry, "board_unread") is None

    mock_api.get_boards.return_value = [{"id": 7, "nome": "Bacheca tutori"}]
    await entry.runtime_data.family.async_refresh()
    await hass.async_block_till_done()

    assert _family_state(hass, entry, "board_unread").state == "2"


async def test_board_option_limits_the_list_not_the_counts(hass: HomeAssistant, mock_api):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=ENTRY_DATA,
        options={"board_documents": 2},
        unique_id="genitore@example.com",
        version=2,
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    documents = _family_state(hass, entry, "board_documents")
    assert len(documents.attributes["elenco"]) == 2  # solo i 2 più recenti mostrati
    # ma i non letti e le adesioni sono contati su tutti i documenti
    assert _family_state(hass, entry, "board_unread").state == "2"
    assert _family_state(hass, entry, "board_adhesions").state == "1"


async def test_absence_and_vote_lists_on_entities(hass: HomeAssistant, mock_api):
    await _setup(hass)

    absences = hass.states.get(_entity_id(hass, "sensor", "101_absence_count"))
    assert absences.state == "2"
    assert [a["data"] for a in absences.attributes["elenco"]][:2] == ["2026-11-27", "2026-11-25"]
    to_justify = hass.states.get(_entity_id(hass, "sensor", "101_unjustified_count"))
    assert to_justify.state == "1"
    assert to_justify.attributes["elenco"][0]["da_giustificare"] is True
    assert to_justify.attributes["da_giustificare"] == 1

    last_vote = hass.states.get(_entity_id(hass, "sensor", "102_last_vote"))
    assert [v["materia"] for v in last_vote.attributes["ultimi_voti"]] == [
        "GEOGRAFIA",
        "MATEMATICA",
        "ITALIANO",
    ]


async def test_event_sensors(hass: HomeAssistant, mock_api):
    await _setup(hass)

    unread = hass.states.get(_entity_id(hass, "sensor", "101_events_unread"))
    assert unread.state == "1"
    assert unread.attributes["elenco"][0]["nome"] == "Uscita al museo"

    adhesions = hass.states.get(_entity_id(hass, "sensor", "101_event_adhesions"))
    assert adhesions.state == "1"  # l'altra circolare ha già l'adesione espressa
    assert adhesions.attributes["elenco"][0]["origine"] == "classe"


async def test_subject_votes_sensor_for_judgments(hass: HomeAssistant, mock_api):
    """Alla primaria non c'è la Media, ma la vista per materia sì."""
    await _setup(hass)

    registry = er.async_get(hass)
    assert registry.async_get_entity_id("sensor", DOMAIN, "102_average") is None

    giulia = hass.states.get(_entity_id(hass, "sensor", "102_subject_votes"))
    assert giulia.state == "1"  # una materia con voti
    assert [m["materia"] for m in giulia.attributes["elenco"]] == ["GEOGRAFIA", "ARTE E IMMAGINE"]
    assert giulia.attributes["elenco"][0]["voti"][0]["valutazione"] == "Intermedio"

    marco = hass.states.get(_entity_id(hass, "sensor", "101_subject_votes"))
    assert marco.state == "2"
    assert marco.attributes["elenco"][0]["media"] == 8.0


async def test_next_due_sensor(hass: HomeAssistant, mock_api):
    await _setup(hass)

    marco = hass.states.get(_entity_id(hass, "sensor", "101_homework_next_due"))
    assert marco.state == "1"
    assert marco.attributes["data"] == "2026-12-02"
    assert marco.attributes["giorni_mancanti"] == 1
    assert marco.attributes["elenco"][0]["materia"] == "Inglese"


async def test_lesson_summary_attribute(hass: HomeAssistant, mock_api):
    await _setup(hass)

    today = hass.states.get(_entity_id(hass, "sensor", "101_lessons_today"))
    assert [(x["ore"], x["materia"]) for x in today.attributes["riepilogo"]] == [
        ("1ª", "MATEMATICA"),
        ("2ª", "ITALIANO"),
        ("2ª", "INGLESE"),
    ]
    recent = hass.states.get(_entity_id(hass, "sensor", "101_lessons_recent"))
    assert len(recent.attributes["riepilogo"]) == 4


async def test_homework_days_option_reaches_the_coordinator(hass: HomeAssistant, mock_api):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=ENTRY_DATA,
        options={"homework_days": 60},
        unique_id="genitore@example.com",
        version=2,
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert all(c.homework_days == 60 for c in entry.runtime_data.coordinators.values())
    # 60 giorni = 4 richieste per figlio (16 + 16 + 16 + 12), 8 in tutto
    assert mock_api.get_homework_range.await_count == 8


async def test_hidden_subjects_are_left_out_of_lessons(hass: HomeAssistant, mock_api):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=ENTRY_DATA,
        options={"hidden_subjects": ["inglese", "Storia"]},
        unique_id="genitore@example.com",
        version=2,
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    today = hass.states.get(_entity_id(hass, "sensor", "101_lessons_today"))
    subjects = [lesson["materia"] for lesson in today.attributes["elenco"]]
    assert subjects == ["MATEMATICA", "ITALIANO"]
    recent = hass.states.get(_entity_id(hass, "sensor", "101_lessons_recent"))
    assert "STORIA" not in [lesson["materia"] for lesson in recent.attributes["elenco"]]


async def test_options_hidden_subjects_default_empty_and_suggests_seen(
    hass: HomeAssistant, mock_api
):
    entry = MockConfigEntry(
        domain=DOMAIN, data=ENTRY_DATA, unique_id="genitore@example.com", version=2
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert "hidden_subjects" not in entry.options  # di default non si nasconde nulla

    result = await hass.config_entries.options.async_init(entry.entry_id)
    schema = result["data_schema"].schema
    key = next(k for k in schema if k == "hidden_subjects")
    assert key.default() == []
    # le materie davvero viste nelle lezioni, da cui scegliere
    assert {"INGLESE", "ITALIANO", "MATEMATICA", "STORIA"} <= set(schema[key].config["options"])
