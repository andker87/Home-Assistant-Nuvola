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


def homework_for(student_id: int, day: str) -> list[dict[str, Any]]:
    """Compiti finti: Marco ne ha due oggi e uno domani, Giulia uno domani."""
    data = {
        (101, TODAY_DDMMYYYY): [
            {"materia": "Matematica", "descrizione": "Pag. 12 es. 1-5", "docente": "Bianchi"},
            {"materia": "Italiano", "descrizione": "Leggere il cap. 3", "docente": "Verdi"},
        ],
        (101, TOMORROW_DDMMYYYY): [
            {"materia": "Inglese", "descrizione": "Imparare i colori", "docente": "Neri"},
        ],
        (102, TOMORROW_DDMMYYYY): [
            {"materia": "Storia", "descrizione": "Ripassare i Romani", "docente": "Gialli"},
        ],
    }
    return data.get((student_id, day), [])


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
    api.get_votes = AsyncMock(
        return_value=[
            {"valore": "8", "data": "2026-11-20", "materia": "Matematica"},
            {"valore": "7½", "data": "2026-11-25", "materia": "Italiano"},
            {"valore": "6", "data": "2026-11-10", "visibile": False},
        ]
    )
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
