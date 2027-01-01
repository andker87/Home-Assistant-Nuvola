"""Fixture comuni: un account Nuvola finto con due studenti."""

from __future__ import annotations

from collections.abc import Generator
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.nuvola.const import (
    CONF_PASSWORD,
    CONF_STUDENT_IDS,
    CONF_USERNAME,
)

TODAY = "2026-12-01"  # martedì
TODAY_DDMMYYYY = "01-12-2026"
TOMORROW_DDMMYYYY = "02-12-2026"

STUDENTS: list[dict[str, Any]] = [
    {"id": 101, "nome": "Marco", "cognome": "Rossi"},
    {"id": 102, "nomeCompleto": "Giulia Rossi"},
]

ENTRY_DATA = {
    CONF_USERNAME: "genitore@example.com",
    CONF_PASSWORD: "segreta",
    CONF_STUDENT_IDS: [101, 102],
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Permette a Home Assistant di caricare custom_components/nuvola."""
    return


def _hw(materia: str, testo: list[str], docente: str, allegati: int = 0) -> dict[str, Any]:
    """Compito nella forma reale di /compito/elenco/{data}."""
    return {
        "materia": materia,
        "descrizioneCompito": testo,
        "docente": docente,
        "nomeArgomento": None,
        "idArgomento": None,
        "dataAssegnazione": "2026-11-28T00:00:00+01:00",
        "dataConsegna": "2026-12-01T00:00:00+01:00",
        "allegati": [{"id": f"file-{i}", "nome": f"file{i}.pdf"} for i in range(allegati)],
        "classe": "3A",
        "classeId": 7,
    }


def homework_for(student_id: int, day: str) -> list[dict[str, Any]]:
    """Compiti finti: Marco ne ha due oggi e uno domani, Giulia uno domani."""
    data = {
        (101, TODAY_DDMMYYYY): [
            _hw("Matematica", ["Pag. 12 es. 1-5", "Ripassare le tabelline"], "Bianchi", 1),
            _hw("Italiano", ["Leggere il cap. 3"], "Verdi"),
        ],
        (101, TOMORROW_DDMMYYYY): [
            _hw("Inglese", ["Imparare i colori"], "Neri"),
        ],
        (102, TOMORROW_DDMMYYYY): [
            _hw("Storia", ["Ripassare i Romani"], "Gialli"),
        ],
    }
    return data.get((student_id, day), [])


def _topic(materia, docente, argomento, **extra):
    """Argomento nella forma documentata di /argomento-lezione/elenco/{data}."""
    return {
        "id": 1,
        "materia": materia,
        "docente": docente,
        "tipo": "Lezione ordinaria",
        "nomeArgomento": argomento,
        "annotazioni": None,
        "descrizioneEstesa": None,
        "compresenza": "",
        "allegati": [],
        "cofirme": [],
        "video_youtube": [],
        **extra,
    }


def lessons_for(student_id: int, day: str) -> list[dict[str, Any]]:
    """Marco: due ore oggi (la seconda con due argomenti) e una ieri; Giulia nessuna."""
    if student_id != 101:
        return []
    hours = {
        TODAY_DDMMYYYY: [
            {
                "numeroOra": 1,
                "inizioOra": "08:15",
                "fineOra": "09:15",
                "argomenti": [_topic("MATEMATICA", "VERDI LAURA", "Equazioni di primo grado")],
            },
            {
                "numeroOra": 2,
                "inizioOra": "09:15",
                "fineOra": "10:15",
                "argomenti": [
                    _topic(
                        "ITALIANO",
                        "FERRARI DANIELA",
                        "Lettura brano pag. 88",
                        descrizioneEstesa=["Prima parte", "Seconda parte"],
                        annotazioni="Portare il quaderno",
                        allegati=[{"nome": "brano.pdf"}],
                        video_youtube=["abc", "def"],
                    ),
                    _topic("INGLESE", "ROSSI ANNA", "Colours"),
                ],
            },
        ],
        "30-11-2026": [
            {
                "numeroOra": 1,
                "inizioOra": "08:15",
                "fineOra": "09:15",
                "argomenti": [_topic("STORIA", "BIANCHI LUCA", "I Romani")],
            },
        ],
    }.get(day)
    return [{"classe": "3A", "classeId": 7, "ore": hours}] if hours else []


def _days(start, end):
    day = start
    while day <= end:
        yield day
        day += timedelta(days=1)


def homework_range(student_id: int, start, end) -> list[dict[str, Any]]:
    """Compiti tra due date, come la richiesta per intervalli di Nuvola: elenco piatto,
    con i giorni non in ordine e la data di consegna in ogni compito."""
    per_day = []
    for day in _days(start, end):
        stamp = f"{day.isoformat()}T00:00:00+01:00"
        per_day.append(
            [
                {**item, "dataConsegna": stamp}
                for item in homework_for(student_id, f"{day:%d-%m-%Y}")
            ]
        )
    return [item for day_items in reversed(per_day) for item in day_items]


def lessons_range(student_id: int, start, end) -> list[dict[str, Any]]:
    """Argomenti tra due date: un solo blocco con tutte le ore, ognuna col suo giorno."""
    hours = []
    for day in _days(start, end):
        for block in lessons_for(student_id, f"{day:%d-%m-%Y}"):
            hours.extend(
                {**hour, "giorno": f"{day.isoformat()}T00:00:00+01:00"} for hour in block["ore"]
            )
    return [{"classe": "3A", "classeId": 7, "ore": hours}] if hours else []


def _absence(ident, day, kind, *, justified, justifiable):
    """Assenza nella forma reale di /assenze."""
    return {
        "id": ident,
        "data": f"{day}T00:00:00+01:00",
        "tipo": kind,
        "giustificata": justified,
        "giustificabile": justifiable,
        "turno": None,
        "tipoAssenza": None,
        "ora": None,
    }


def events_for(student_id: int, endpoint: str) -> list[dict[str, Any]]:
    """Una circolare per classe (uguale per i due figli), con adesione richiesta."""
    if endpoint != "eventi-classe":
        return []
    return [
        {
            "id": 55,
            "tipo": "Circolare",
            "nome": "Uscita al museo",
            "descrizione": "Si allega circolare",
            "dataInizio": "2026-11-21",
            "oraInizio": "16:25",
            "dataFine": "2026-11-21",
            "oraFine": "17:25",
            "docente": "Bianchi",
            "annotazioni": None,
            "visto": False,
            "allegati": [{"id": "a-1", "nome": "circolare.pdf", "mimeType": "application/pdf"}],
            "linkVideo": [],
            "coloreSfondo": "#fff",
            "coloreTesto": "#000",
            "coloreBordo": "#ccc",
            "idNotifica": 9,
            "adesioneRichiesta": True,
            "scadenzaAdesione": "2026-12-10",
            "adesioneEspressa": None,
        },
        {
            "id": 56,
            "tipo": "Circolare",
            "nome": "Gita già confermata",
            "visto": True,
            "allegati": [],
            "adesioneRichiesta": True,
            "scadenzaAdesione": "2026-12-12",
            "adesioneEspressa": True,
        },
    ]


def _doc(ident, title, day, *, read, adhesion=False, deadline=None, archived=None):
    """Documento nella forma reale di /bacheche-digitali/{id}/documenti."""
    return {
        "id": ident,
        "oggetto": title,
        "nomeVoceTitolario": "CIRCOLARI",
        "numeroRegistro": f"{ident:07d}",
        "dataNumeroRegistro": f"{day}T00:00:00+01:00",
        "dataPubblicazione": f"{day}T00:00:00+01:00",
        "dataArchiviazione": f"{archived}T00:00:00+01:00" if archived else None,
        "adesioneRichiesta": adhesion,
        "dataScadenzaAdesione": f"{deadline}T00:00:00+01:00" if deadline else None,
        "metadata": {"isRead": read},
        "logAbilitato": False,
    }


def board_documents() -> list[dict[str, Any]]:
    """Dal più recente. Non letti attivi: 30 e 27. Adesioni in scadenza: solo la 29."""
    return [
        _doc(30, "Sciopero del 4 dicembre", "2026-11-30", read=False),
        _doc(29, "Uscita didattica", "2026-11-21", read=True, adhesion=True, deadline="2026-12-10"),
        _doc(
            28,
            "Vecchia circolare archiviata",
            "2026-11-12",
            read=False,
            adhesion=True,
            deadline="2026-11-26",
            archived="2026-11-25",
        ),
        _doc(
            27, "Adesione scaduta", "2026-11-05", read=False, adhesion=True, deadline="2026-11-20"
        ),
    ]


def documents_page(student_id, board_id, limit, offset=0, *, documents=None):
    """Una pagina di documenti, come la risposta {count, data} di Nuvola."""
    docs = board_documents() if documents is None else documents
    return docs[offset : offset + limit], len(docs)


def subjects_for(student_id: int, period_id: int) -> list[dict[str, Any]]:
    """Vista per materia: Marco ha voti numerici, Giulia (primaria) giudizi."""

    def subject(ident, name, votes, media=None):
        return {
            "id": ident,
            "materia": name,
            "conteggioVoti": len(votes),
            "media": media,
            "tipo": None,
            "voti": [{"data": f"{day}T00:00:00+01:00", "valutazione": v} for day, v in votes],
        }

    if student_id == 101:
        return [
            subject(1, "MATEMATICA", [("2026-11-20", "8"), ("2026-11-05", "7½")], "8,0"),
            subject(2, "ITALIANO", [("2026-11-25", "7")], "7"),
            subject(3, "SERVIZIO MENSA", []),
        ]
    return [
        subject(4, "GEOGRAFIA", [("2026-11-16", "Intermedio"), ("2026-11-02", "Avanzato")]),
        subject(5, "ARTE E IMMAGINE", []),
    ]


def _vote(materia, valutazione, numero, data, fa_media=True, tipo="ORALE"):
    """Voto nella forma reale di /voti."""
    return {
        "data": data,
        "docente": "Bianchi",
        "tipologia": tipo,
        "valutazione": valutazione,
        "valutazioneMatematica": numero,
        "faMedia": fa_media,
        "peso": "100%",
        "descrizione": f"Verifica di {materia.lower()}",
        "nomeMateria": materia,
        "idMateria": 1,
    }


def votes_for(student_id: int) -> list[dict[str, Any]]:
    """Marco: voti numerici. Giulia (primaria): giudizi che non fanno media.

    Come l'API reale, i voti arrivano dal più recente.
    """
    if student_id == 101:
        return [
            _vote("Italiano", "7½", "7.5", "2026-11-25"),
            _vote("Storia", "9", "9", "2026-11-25", tipo="SCRITTO"),
            _vote("Matematica", "8", "8", "2026-11-20", tipo="SCRITTO"),
            {**_vote("Scienze", "6", "6", "2026-11-10"), "visibile": False},
        ]
    return [
        _vote("GEOGRAFIA", "Intermedio", "0", "2026-11-16", fa_media=False),
        _vote("MATEMATICA", "Intermedio", "0", "2026-11-16", fa_media=False),
        _vote("ITALIANO", "Avanzato", "0", "2026-11-02", fa_media=False),
    ]


def report_documents_for(student_id: int) -> list[dict[str, Any]]:
    """Documenti di scrutinio nella forma reale di /scrutinio/documenti: Marco ne ha uno."""
    if student_id != 101:
        return []
    return [
        {
            "nome": "1° QUADRIMESTRE",
            "documenti": [
                {
                    "id": 1555,
                    "nome": "Pagella",
                    "tipo": "documento-custom",
                    "spiegazione": "Documento di valutazione",
                }
            ],
        }
    ]


def _note(ident, day, tipologia, materia, docente, testo):
    """Nota nella forma reale di /alunno/{id}/note."""
    return {
        "id": ident,
        "data": f"{day}T00:00:00+01:00",
        "tipologia": tipologia,
        "materia": materia,
        "docente": docente,
        "descrizione": testo,
        "letta": False,
    }


def make_api_mock() -> MagicMock:
    """Un NuvolaApi finto con risposte realistiche per entrambi gli studenti."""
    api = MagicMock()
    api.login = AsyncMock()
    api.close = AsyncMock()
    api.get_students = AsyncMock(return_value=STUDENTS)
    api.get_periods = AsyncMock(
        return_value=[
            {"id": 1, "nome": "1° QUADRIMESTRE", "corrente": True},
            {"id": 2, "nome": "2° QUADRIMESTRE", "corrente": False},
        ]
    )
    api.get_votes = AsyncMock(side_effect=votes_for)
    api.get_subject_votes = AsyncMock(side_effect=subjects_for)
    api.get_absences = AsyncMock(
        return_value=[
            _absence(1, "2026-11-25", "ASSENZA", justified=True, justifiable=False),
            _absence(2, "2026-11-27", "ASSENZA", justified=False, justifiable=True),
            _absence(3, "2026-11-10", "RITARDO", justified=True, justifiable=False),
            _absence(4, "2026-09-22", "USCITA", justified=True, justifiable=False),
        ]
    )
    api.get_notes = AsyncMock(return_value=[])
    api.get_report_documents = AsyncMock(side_effect=report_documents_for)
    api.get_notification_count = AsyncMock(return_value=3)
    api.get_homework_range = AsyncMock(side_effect=homework_range)
    api.get_lessons_range = AsyncMock(side_effect=lessons_range)
    api.get_events = AsyncMock(side_effect=events_for)
    api.get_boards = AsyncMock(return_value=[{"id": 7, "nome": "Bacheca tutori"}])
    api.get_board_documents = AsyncMock(side_effect=documents_page)
    api.get_payments = AsyncMock(
        return_value=[
            {"nomeAlunno": "Marco", "cognomeAlunno": "Rossi", "importo": 10},
            {"nomeCompleto": "Giulia Rossi", "importo": 20},
            {"descrizione": "Pagamento senza nome", "importo": 99},
        ]
    )
    return api


@pytest.fixture
def mock_api() -> Generator[MagicMock]:
    """Sostituisce NuvolaApi ovunque venga creato."""
    api = make_api_mock()
    with (
        patch("custom_components.nuvola.NuvolaApi", return_value=api),
        patch("custom_components.nuvola.config_flow.NuvolaApi", return_value=api),
    ):
        yield api
