"""Test dell'elaborazione dati del coordinator, con API finta."""

from __future__ import annotations

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.nuvola.api import NuvolaApiError
from custom_components.nuvola.coordinator import NuvolaCoordinator, _date, _num

from .conftest import TODAY, make_api_mock


@pytest.fixture(autouse=True)
def _freeze_today(freezer):
    freezer.move_to(f"{TODAY} 08:00:00")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("8", 8.0), ("7,5", 7.5), ("6½", 6.5), (" 9 ", 9.0), ("assente", None), (None, None)],
)
def test_num(raw, expected):
    assert _num(raw) == expected


@pytest.mark.parametrize("raw", ["2026-11-20", "20-11-2026", "20/11/2026", "2026-11-20T10:00:00"])
def test_date_formats(raw):
    assert _date(raw).isoformat() == "2026-11-20"


async def test_homework_collected_by_day(hass: HomeAssistant):
    api = make_api_mock()
    data = await NuvolaCoordinator(hass, api, 101)._async_update_data()

    assert [(h["data"], h["materia"]) for h in data["homework"]] == [
        ("2026-12-01", "Matematica"),
        ("2026-12-01", "Italiano"),
        ("2026-12-02", "Inglese"),
    ]
    # 14 giorni di compiti, una chiamata per giorno, data nel formato gg-mm-aaaa
    assert api.get_homework.await_count == 14
    assert api.get_homework.await_args_list[0].args == (101, "01-12-2026")


async def test_homework_text_and_details(hass: HomeAssistant):
    """Il testo è in descrizioneCompito, una lista di stringhe."""
    data = await NuvolaCoordinator(hass, make_api_mock(), 101)._async_update_data()

    assert data["homework"][0] == {
        "data": "2026-12-01",
        "materia": "Matematica",
        "descrizione": "Pag. 12 es. 1-5\nRipassare le tabelline",
        "docente": "Bianchi",
        "assegnato_il": "2026-11-28",
        "allegati": 1,
    }
    assert data["homework"][1]["descrizione"] == "Leggere il cap. 3"
    assert data["homework"][1]["allegati"] == 0


async def test_homework_day_failure_is_skipped(hass: HomeAssistant):
    api = make_api_mock()
    original = api.get_homework.side_effect

    def flaky(student_id, day):
        if day == "01-12-2026":
            raise NuvolaApiError("boom")
        return original(student_id, day)

    api.get_homework.side_effect = flaky
    data = await NuvolaCoordinator(hass, api, 101)._async_update_data()

    assert [h["materia"] for h in data["homework"]] == ["Inglese"]


async def test_lessons_flattened_newest_day_first(hass: HomeAssistant):
    data = await NuvolaCoordinator(hass, make_api_mock(), 101)._async_update_data()

    assert [(x["data"], x["ora"], x["materia"]) for x in data["lessons"]] == [
        ("2026-12-01", 1, "MATEMATICA"),
        ("2026-12-01", 2, "ITALIANO"),
        ("2026-12-01", 2, "INGLESE"),
        ("2026-11-30", 1, "STORIA"),
    ]


async def test_lesson_details(hass: HomeAssistant):
    data = await NuvolaCoordinator(hass, make_api_mock(), 101)._async_update_data()

    assert data["lessons"][1] == {
        "data": "2026-12-01",
        "ora": 2,
        "dalle": "09:15",
        "alle": "10:15",
        "materia": "ITALIANO",
        "docente": "FERRARI DANIELA",
        "tipo": "Lezione ordinaria",
        "argomento": "Lettura brano pag. 88",
        "descrizione": "Prima parte\nSeconda parte",
        "note": "Portare il quaderno",
        "allegati": 1,
        "video": 2,
    }
    assert data["lessons"][0]["descrizione"] == ""
    assert data["lessons"][0]["allegati"] == 0


async def test_lessons_cover_five_calendar_days_without_sunday(hass: HomeAssistant):
    api = make_api_mock()
    await NuvolaCoordinator(hass, api, 101)._async_update_data()

    # 01/12/2026 è martedì: oggi e i 4 giorni precedenti, ma la domenica non si chiede
    days = [call.args[1] for call in api.get_lessons.await_args_list]
    assert days == ["01-12-2026", "30-11-2026", "28-11-2026", "27-11-2026"]


async def test_lessons_failure_is_not_fatal(hass: HomeAssistant):
    api = make_api_mock()
    api.get_lessons.side_effect = NuvolaApiError("non disponibile")

    data = await NuvolaCoordinator(hass, api, 101)._async_update_data()

    assert data["lessons"] == []
    assert len(data["homework"]) == 3  # il resto continua a funzionare


async def test_stats(hass: HomeAssistant):
    data = await NuvolaCoordinator(hass, make_api_mock(), 101)._async_update_data()

    # il voto non visibile (Scienze) è escluso
    assert len(data["votes"]) == 3
    assert data["stats"]["average_votes"] == 8.17
    assert data["stats"]["average_subjects"] == 7.5
    assert data["has_average"] is True
    assert data["stats"]["absence_count"] == 2
    assert data["stats"]["late_count"] == 1
    assert data["stats"]["exit_count"] == 1
    assert data["stats"]["unjustified_count"] == 1
    assert data["notifications"] == 3


async def test_last_vote_uses_api_order_on_same_day(hass: HomeAssistant):
    data = await NuvolaCoordinator(hass, make_api_mock(), 101)._async_update_data()

    assert data["last_vote"] == {
        "data": "2026-11-25",
        "materia": "Italiano",
        "valutazione": "7½",
        "tipo": "ORALE",
        "docente": "Bianchi",
        "descrizione": "Verifica di italiano",
    }
    assert [v["materia"] for v in data["last_day_votes"]] == ["Italiano", "Storia"]


async def test_primary_school_judgments_have_no_average(hass: HomeAssistant):
    """Alla primaria i voti sono giudizi con faMedia false."""
    data = await NuvolaCoordinator(hass, make_api_mock(), 102)._async_update_data()

    assert data["has_average"] is False
    assert data["stats"]["average_votes"] is None
    assert data["last_vote"]["materia"] == "GEOGRAFIA"
    assert data["last_vote"]["valutazione"] == "Intermedio"
    assert [v["materia"] for v in data["last_day_votes"]] == ["GEOGRAFIA", "MATEMATICA"]


async def test_student_without_votes(hass: HomeAssistant):
    api = make_api_mock()
    api.get_votes.side_effect = None
    api.get_votes.return_value = []
    data = await NuvolaCoordinator(hass, api, 101)._async_update_data()

    assert data["last_vote"] is None
    assert data["last_day_votes"] == []
    # senza voti non si sa ancora se la media avrà senso
    assert data["has_average"] is False


async def test_payments_filtered_by_student(hass: HomeAssistant):
    api = make_api_mock()
    marco = await NuvolaCoordinator(hass, api, 101)._async_update_data()
    giulia = await NuvolaCoordinator(hass, api, 102)._async_update_data()

    # i pagamenti senza nome non vengono assegnati a nessuno
    assert [p["importo"] for p in marco["payments"]] == [10]
    assert [p["importo"] for p in giulia["payments"]] == [20]


async def test_optional_endpoints_may_fail(hass: HomeAssistant):
    api = make_api_mock()
    api.get_events.side_effect = NuvolaApiError("non disponibile")
    api.get_payments.side_effect = NuvolaApiError("non disponibile")
    api.get_subject_votes.side_effect = NuvolaApiError("non disponibile")

    data = await NuvolaCoordinator(hass, api, 101)._async_update_data()

    assert data["events"] == []
    assert data["payments"] == []
    assert data["subjects"] == []
    assert data["stats"]["average_subjects"] is None


async def test_unknown_student_fails(hass: HomeAssistant):
    with pytest.raises(UpdateFailed, match="Studente non trovato"):
        await NuvolaCoordinator(hass, make_api_mock(), 999)._async_update_data()


async def test_api_error_becomes_update_failed(hass: HomeAssistant):
    api = make_api_mock()
    api.get_votes.side_effect = NuvolaApiError("Nuvola HTTP 500")

    with pytest.raises(UpdateFailed, match="HTTP 500"):
        await NuvolaCoordinator(hass, api, 101)._async_update_data()
