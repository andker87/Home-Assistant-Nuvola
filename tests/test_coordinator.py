"""Test dell'elaborazione dati del coordinator, con API finta."""

from __future__ import annotations

from datetime import date

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.nuvola.api import NuvolaApiError
from custom_components.nuvola.coordinator import (
    NuvolaCoordinator,
    NuvolaFamilyCoordinator,
    _date,
    _num,
    date_chunks,
    subject_entry,
    summarize_lessons,
)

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


async def test_homework_collected_in_16_day_chunks(hass: HomeAssistant):
    api = make_api_mock()
    data = await NuvolaCoordinator(hass, api, 101)._async_update_data()

    # il risultato è ordinato per data anche se Nuvola non lo ordina
    assert [(h["data"], h["materia"]) for h in data["homework"]] == [
        ("2026-12-01", "Matematica"),
        ("2026-12-01", "Italiano"),
        ("2026-12-02", "Inglese"),
    ]
    # 30 giorni di default = 2 richieste (16 + 14), non 30
    assert [call.args[1:] for call in api.get_homework_range.await_args_list] == [
        (date(2026, 12, 1), date(2026, 12, 16)),
        (date(2026, 12, 17), date(2026, 12, 30)),
    ]


async def test_homework_horizon_is_configurable(hass: HomeAssistant):
    api = make_api_mock()
    await NuvolaCoordinator(hass, api, 101, homework_days=40)._async_update_data()

    assert [call.args[1:] for call in api.get_homework_range.await_args_list] == [
        (date(2026, 12, 1), date(2026, 12, 16)),
        (date(2026, 12, 17), date(2027, 1, 1)),
        (date(2027, 1, 2), date(2027, 1, 9)),
    ]


async def test_homework_beyond_the_old_14_days_is_seen(hass: HomeAssistant):
    """Compiti per le vacanze: consegna a 25 giorni da oggi."""
    api = make_api_mock()
    original = api.get_homework_range.side_effect

    def with_holiday(student_id, start, end):
        items = original(student_id, start, end)
        if start <= date(2026, 12, 26) <= end:
            items.append(
                {
                    "materia": "Italiano",
                    "descrizioneCompito": ["Leggere il libro"],
                    "docente": "Verdi",
                    "dataAssegnazione": "2026-12-22T00:00:00+01:00",
                    "dataConsegna": "2026-12-26T00:00:00+01:00",
                    "allegati": [],
                }
            )
        return items

    api.get_homework_range.side_effect = with_holiday
    data = await NuvolaCoordinator(hass, api, 101)._async_update_data()

    assert data["homework"][-1]["data"] == "2026-12-26"
    assert data["homework"][-1]["descrizione"] == "Leggere il libro"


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


async def test_homework_chunk_failure_is_skipped(hass: HomeAssistant):
    api = make_api_mock()
    original = api.get_homework_range.side_effect
    calls = []

    def flaky(student_id, start, end):
        calls.append(start)
        if len(calls) == 1:
            raise NuvolaApiError("boom")
        return original(student_id, start, end)

    api.get_homework_range.side_effect = flaky
    data = await NuvolaCoordinator(hass, api, 101)._async_update_data()

    assert len(calls) == 2  # il secondo blocco viene letto lo stesso
    assert data["homework"] == []  # quelli del primo blocco mancano


def test_date_chunks():
    assert list(date_chunks(date(2026, 12, 1), date(2026, 12, 16))) == [
        (date(2026, 12, 1), date(2026, 12, 16))
    ]
    assert list(date_chunks(date(2026, 12, 1), date(2026, 12, 17))) == [
        (date(2026, 12, 1), date(2026, 12, 16)),
        (date(2026, 12, 17), date(2026, 12, 17)),
    ]
    assert list(date_chunks(date(2026, 12, 2), date(2026, 12, 1))) == []
    # nessun blocco supera i 16 giorni inclusi (15 di differenza)
    for start, end in date_chunks(date(2026, 12, 1), date(2027, 3, 1)):
        assert (end - start).days <= 15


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


async def test_lessons_one_request_for_the_last_five_days(hass: HomeAssistant):
    api = make_api_mock()
    await NuvolaCoordinator(hass, api, 101)._async_update_data()

    # oggi e i 4 giorni precedenti, in una sola richiesta
    api.get_lessons_range.assert_awaited_once_with(101, date(2026, 11, 27), date(2026, 12, 1))


async def test_lessons_failure_is_not_fatal(hass: HomeAssistant):
    api = make_api_mock()
    api.get_lessons_range.side_effect = NuvolaApiError("non disponibile")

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


async def test_absence_list_newest_first_with_to_justify(hass: HomeAssistant):
    data = await NuvolaCoordinator(hass, make_api_mock(), 101)._async_update_data()

    assert [(a["tipo"], a["data"]) for a in data["absence_list"]] == [
        ("Assenza", "2026-11-27"),
        ("Assenza", "2026-11-25"),
        ("Ritardo", "2026-11-10"),
        ("Uscita", "2026-09-22"),
    ]
    assert [a["data"] for a in data["to_justify"]] == ["2026-11-27"]
    assert [a["data"] for a in data["unjustified_list"]] == ["2026-11-27"]
    assert data["stats"]["unjustified_count"] == 1


async def test_unjustified_counts_all_even_if_not_justifiable(hass: HomeAssistant):
    """Le assenze recenti hanno giustificabile=false ma l'app le dà come non giustificate."""
    api = make_api_mock()
    api.get_absences.return_value = [
        {"data": "2026-12-01", "tipo": "ASSENZA", "giustificata": False, "giustificabile": False},
        {"data": "2026-11-30", "tipo": "ASSENZA", "giustificata": False, "giustificabile": False},
        {"data": "2026-11-20", "tipo": "ASSENZA", "giustificata": False, "giustificabile": True},
        {"data": "2026-11-10", "tipo": "ASSENZA", "giustificata": True, "giustificabile": False},
    ]
    data = await NuvolaCoordinator(hass, api, 101)._async_update_data()

    assert data["stats"]["unjustified_count"] == 3
    assert len(data["unjustified_list"]) == 3
    assert [a["data"] for a in data["to_justify"]] == ["2026-11-20"]


async def test_recent_votes_follow_api_order(hass: HomeAssistant):
    data = await NuvolaCoordinator(hass, make_api_mock(), 102)._async_update_data()

    assert [v["materia"] for v in data["recent_votes"]] == ["GEOGRAFIA", "MATEMATICA", "ITALIANO"]


async def test_events_have_origin_and_no_graphics(hass: HomeAssistant):
    data = await NuvolaCoordinator(hass, make_api_mock(), 101)._async_update_data()

    first = data["events"][0]
    assert first["origine"] == "classe"
    assert first["allegati"] == ["circolare.pdf"]
    assert not {"coloreSfondo", "coloreTesto", "coloreBordo", "idNotifica"} & set(first)
    assert first["visto"] is False


async def test_family_documents_deduplicated_across_students(hass: HomeAssistant):
    api = make_api_mock()
    data = await NuvolaFamilyCoordinator(hass, api, [101, 102], 25)._async_update_data()

    assert data["boards"] == ["Bacheca tutori"]
    assert data["total"] == 4
    assert [d["id"] for d in data["documents"]] == [30, 29, 28, 27]
    assert api.get_boards.await_count == 2  # una per figlio, perché serve il contesto
    # i documenti si leggono una volta sola, a pagine da 200
    api.get_board_documents.assert_awaited_once_with(101, 7, 200, 0)


async def test_family_document_fields(hass: HomeAssistant):
    data = await NuvolaFamilyCoordinator(hass, make_api_mock(), [101], 25)._async_update_data()

    assert data["documents"][1] == {
        "id": 29,
        "bacheca_id": 7,
        "bacheca": "Bacheca tutori",
        "titolo": "Uscita didattica",
        "categoria": "CIRCOLARI",
        "numero": "0000029",
        "data_numero": "2026-11-21",
        "pubblicato_il": "2026-11-21",
        "archiviato_il": None,
        "letto": True,
        "adesione_richiesta": True,
        "scadenza_adesione": "2026-12-10",
        "registro_letture": False,
    }


async def test_family_limit_only_shortens_the_list(hass: HomeAssistant):
    data = await NuvolaFamilyCoordinator(hass, make_api_mock(), [101], 2)._async_update_data()

    assert [d["id"] for d in data["documents"]] == [30, 29]
    # ma l'elenco completo resta a disposizione dei conteggi
    assert [d["id"] for d in data["all_documents"]] == [30, 29, 28, 27]


async def test_family_reads_all_pages(hass: HomeAssistant):
    """450 documenti: tre pagine (200, 200, 50), non una sola."""
    from .conftest import documents_page

    big = [
        {
            "id": n,
            "oggetto": f"Documento {n}",
            "dataPubblicazione": "2026-11-01T00:00:00+01:00",
            "metadata": {"isRead": n % 3 != 0},
        }
        for n in range(450, 0, -1)
    ]
    api = make_api_mock()
    api.get_board_documents.side_effect = lambda s, b, limit, offset=0: documents_page(
        s, b, limit, offset, documents=big
    )

    data = await NuvolaFamilyCoordinator(hass, api, [101], 25)._async_update_data()

    assert [call.args[3] for call in api.get_board_documents.await_args_list] == [0, 200, 400]
    assert data["total"] == 450
    assert len(data["all_documents"]) == 450
    assert len(data["documents"]) == 25


async def test_family_stops_at_safety_cap(hass: HomeAssistant):
    from .conftest import documents_page

    huge = [{"id": n, "metadata": {"isRead": True}} for n in range(5000, 0, -1)]
    api = make_api_mock()
    api.get_board_documents.side_effect = lambda s, b, limit, offset=0: documents_page(
        s, b, limit, offset, documents=huge
    )

    data = await NuvolaFamilyCoordinator(hass, api, [101], 25)._async_update_data()

    assert api.get_board_documents.await_count == 5  # 1000 documenti al massimo
    assert len(data["all_documents"]) == 1000


async def test_family_without_boards(hass: HomeAssistant):
    api = make_api_mock()
    api.get_boards.return_value = []

    data = await NuvolaFamilyCoordinator(hass, api, [101, 102], 25)._async_update_data()

    assert data["boards"] == []
    assert data["documents"] == []
    api.get_board_documents.assert_not_awaited()


async def test_family_errors_are_not_fatal(hass: HomeAssistant):
    api = make_api_mock()
    api.get_boards.side_effect = NuvolaApiError("non disponibile")

    data = await NuvolaFamilyCoordinator(hass, api, [101], 25)._async_update_data()

    assert data["boards"] == []


async def test_family_invalid_credentials_start_reauth(hass: HomeAssistant):
    from homeassistant.exceptions import ConfigEntryAuthFailed

    from custom_components.nuvola.api import NuvolaInvalidCredentials

    api = make_api_mock()
    api.get_boards.side_effect = NuvolaInvalidCredentials("scaduta")

    with pytest.raises(ConfigEntryAuthFailed):
        await NuvolaFamilyCoordinator(hass, api, [101], 25)._async_update_data()


async def test_subject_list_numeric_student(hass: HomeAssistant):
    data = await NuvolaCoordinator(hass, make_api_mock(), 101)._async_update_data()

    assert data["period_name"] is None or isinstance(data["period_name"], str)
    maths = data["subject_list"][0]
    assert maths["materia"] == "MATEMATICA"
    assert maths["media"] == 8.0
    assert maths["numero_voti"] == 2
    assert maths["voti"][0] == {"data": "2026-11-20", "valutazione": "8", "numero": 8.0}
    assert maths["voti"][1]["numero"] == 7.5
    # materia senza voti: presente, vuota
    assert data["subject_list"][2] == {
        "materia": "SERVIZIO MENSA",
        "media": None,
        "voti": [],
        "numero_voti": 0,
    }


async def test_subject_list_judgments_have_no_numbers(hass: HomeAssistant):
    data = await NuvolaCoordinator(hass, make_api_mock(), 102)._async_update_data()

    geography = data["subject_list"][0]
    assert geography["media"] is None
    assert [(v["data"], v["valutazione"], v["numero"]) for v in geography["voti"]] == [
        ("2026-11-16", "Intermedio", None),
        ("2026-11-02", "Avanzato", None),
    ]


def test_subject_entry_tolerates_missing_fields():
    assert subject_entry({"nomeMateria": "ARTE"}) == {
        "materia": "ARTE",
        "media": None,
        "voti": [],
        "numero_voti": 0,
    }


def _lesson(hour, subject="MATEMATICA", topic="Divisioni", day="2026-11-30", teacher="Verdi"):
    return {
        "data": day,
        "ora": hour,
        "dalle": f"{hour + 7:02d}:15",
        "alle": f"{hour + 8:02d}:15",
        "materia": subject,
        "docente": teacher,
        "tipo": "Lezione ordinaria",
        "argomento": topic,
        "descrizione": "",
        "note": "",
        "allegati": 0,
        "video": 0,
    }


def test_summary_merges_consecutive_hours():
    summary = summarize_lessons([_lesson(1), _lesson(2), _lesson(3, "GEOGRAFIA", "Climi")])

    assert [(x["ore"], x["materia"], x["dalle"], x["alle"]) for x in summary] == [
        ("1ª-2ª", "MATEMATICA", "08:15", "10:15"),
        ("3ª", "GEOGRAFIA", "10:15", "11:15"),
    ]
    assert "ora" not in summary[0]


def test_summary_does_not_merge_gaps_or_different_topics():
    summary = summarize_lessons(
        [_lesson(1), _lesson(3), _lesson(4, topic="Frazioni"), _lesson(5, teacher="Rossi")]
    )

    assert [x["ore"] for x in summary] == ["1ª", "3ª", "4ª", "5ª"]


def test_summary_does_not_merge_across_days():
    summary = summarize_lessons([_lesson(8, day="2026-11-30"), _lesson(1, day="2026-11-27")])

    assert [(x["data"], x["ore"]) for x in summary] == [
        ("2026-11-30", "8ª"),
        ("2026-11-27", "1ª"),
    ]


def test_summary_same_hour_twice_is_one_entry():
    """Due righe identiche nella stessa ora (compresenza) non allungano l'intervallo."""
    summary = summarize_lessons([_lesson(2), _lesson(2)])

    assert [x["ore"] for x in summary] == ["2ª"]


def test_summary_empty_and_unknown_hour():
    assert summarize_lessons([]) == []
    entry = _lesson(1)
    entry["ora"] = None
    assert summarize_lessons([entry, dict(entry)])[0]["ore"] is None
