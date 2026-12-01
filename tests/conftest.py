"""Fixture comuni: un account Nuvola finto con due studenti."""

from __future__ import annotations

from collections.abc import Generator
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
        "allegati": [{"nome": f"file{i}.pdf"} for i in range(allegati)],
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


def make_api_mock() -> MagicMock:
    """Un NuvolaApi finto con risposte realistiche per entrambi gli studenti."""
    api = MagicMock()
    api.login = AsyncMock()
    api.close = AsyncMock()
    api.get_students = AsyncMock(return_value=STUDENTS)
    api.get_periods = AsyncMock(
        return_value=[
            {"id": 1, "descrizione": "Primo quadrimestre", "corrente": True},
            {"id": 2, "descrizione": "Secondo quadrimestre", "corrente": False},
        ]
    )
    api.get_votes = AsyncMock(side_effect=votes_for)
    api.get_subject_votes = AsyncMock(
        return_value=[{"materia": "Matematica", "media": "8,0"}, {"media": "7"}]
    )
    api.get_absences = AsyncMock(
        return_value=[
            {"tipo": "Assenza", "giustificata": True},
            {"tipo": "Assenza", "giustificata": False},
            {"tipo": "Ritardo", "giustificata": True},
            {"tipo": "Uscita", "giustificata": True},
        ]
    )
    api.get_notes = AsyncMock(return_value=[])
    api.get_notification_count = AsyncMock(return_value=3)
    api.get_homework = AsyncMock(side_effect=homework_for)
    api.get_lessons = AsyncMock(side_effect=lessons_for)
    api.get_events = AsyncMock(return_value=[])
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
