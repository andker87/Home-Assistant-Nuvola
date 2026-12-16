"""Test del client API: parsing delle risposte e gestione degli errori HTTP."""

from __future__ import annotations

import base64
import json
import re
import time
from datetime import date
from unittest.mock import AsyncMock

import pytest
from aioresponses import aioresponses

from custom_components.nuvola.api import (
    NuvolaApi,
    NuvolaApiError,
    NuvolaAuthError,
)
from custom_components.nuvola.const import API_BASE

STUDENTS_URL = API_BASE + "/alunni"


def make_jwt(name: str, expires_in: float = 1800) -> str:
    """JWT finto con il solo campo exp (la firma non viene verificata)."""
    payload = {"exp": time.time() + expires_in, "nome": name}
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    return f"eyJhbGciOiJSUzI1NiJ9.{body}.firma"


COUNT_URL = re.compile(re.escape(API_BASE + "/alunno/101/notifiche/conteggio") + r".*")


@pytest.fixture
async def api(hass):
    """Client già autenticato: il login completo viene sostituito da un mock."""
    client = NuvolaApi(hass, "utente", "password")
    client._set_tokens("ey.token.iniziale", None)
    client._jwt_expires_at = time.time() + 1800

    async def fake_login():
        client._set_tokens(make_jwt("rinnovato"), None)

    client._login_unlocked = AsyncMock(side_effect=fake_login)
    yield client
    await client.close()


@pytest.fixture
def mocked():
    with aioresponses() as m:
        yield m


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ([{"id": 1}, "rumore", {"id": 2}], [{"id": 1}, {"id": 2}]),
        ({"valori": [{"id": 1}]}, [{"id": 1}]),
        ({"valori": {"id": 1}}, [{"id": 1}]),
        ({"altro": 1}, []),
        (None, []),
    ],
)
def test_values(payload, expected):
    assert NuvolaApi.values(payload) == expected


@pytest.mark.parametrize(
    "payload",
    ["eyJhbGciOi.x.y", {"token": "abc"}, {"access_token": "abc"}, {"jwt": "abc"}],
)
def test_token_found(payload):
    assert NuvolaApi._token(payload)


@pytest.mark.parametrize("payload", ["non-un-jwt", {"altro": "x"}, None])
def test_token_missing(payload):
    with pytest.raises(NuvolaAuthError):
        NuvolaApi._token(payload)


@pytest.mark.parametrize(
    "html",
    [
        '<form><input type="hidden" name="_csrf_token" value="abc123"></form>',
        "<input value='abc123' name='_csrf_token'>",
    ],
)
def test_csrf_found(html):
    assert NuvolaApi._csrf(html) == "abc123"


def test_csrf_missing():
    with pytest.raises(NuvolaAuthError):
        NuvolaApi._csrf("<form><input name='altro'></form>")


async def test_request_sends_bearer_token(api, mocked):
    mocked.get(STUDENTS_URL, payload={"valori": [{"id": 101}]})

    assert await api.get_students() == [{"id": 101}]
    request = next(iter(mocked.requests.values()))[0]
    assert request.kwargs["headers"]["Authorization"] == "Bearer ey.token.iniziale"


async def test_logs_in_when_no_token(api, mocked):
    api._clear_tokens()
    mocked.get(STUDENTS_URL, payload=[])

    await api.get_students()
    api._login_unlocked.assert_awaited_once()


async def test_logs_in_again_when_token_expires(api, mocked):
    api._jwt_expires_at = time.time() + 30  # meno del margine di un minuto
    mocked.get(STUDENTS_URL, payload=[])

    await api.get_students()
    api._login_unlocked.assert_awaited_once()


async def test_401_triggers_one_relogin(api, mocked):
    mocked.get(STUDENTS_URL, status=401)
    mocked.get(STUDENTS_URL, payload=[{"id": 101}])

    assert await api.get_students() == [{"id": 101}]
    api._login_unlocked.assert_awaited_once()


async def test_repeated_401_does_not_loop(api, mocked):
    mocked.get(STUDENTS_URL, status=401)
    mocked.get(STUDENTS_URL, status=401)

    with pytest.raises(NuvolaApiError, match="HTTP 401"):
        await api.get_students()
    api._login_unlocked.assert_awaited_once()


@pytest.mark.parametrize(
    ("status", "message"),
    [(403, "negato"), (404, "non trovata"), (500, "HTTP 500")],
)
async def test_http_errors(api, mocked, status, message):
    mocked.get(STUDENTS_URL, status=status, body="dati personali da non mostrare")

    with pytest.raises(NuvolaApiError, match=message) as err:
        await api.get_students()
    assert "dati personali" not in str(err.value)


async def test_network_error(api, mocked):
    mocked.get(STUDENTS_URL, exception=TimeoutError())

    with pytest.raises(NuvolaApiError, match="Errore di rete"):
        await api.get_students()


@pytest.mark.parametrize(
    ("payload", "expected"),
    [({"count": 4}, 4), ({"conteggio": "2"}, 2), ({"numero": 7}, 7), ({}, 0), ([], 0)],
)
async def test_notification_count(api, mocked, payload, expected):
    mocked.get(COUNT_URL, payload=payload)

    assert await api.get_notification_count(101) == expected


def test_page_reads_count_and_data():
    items, count = NuvolaApi.page({"count": 117, "data": [{"id": 1}, "rumore"]})
    assert items == [{"id": 1}]
    assert count == 117


@pytest.mark.parametrize("payload", [[{"id": 1}], {"valori": [{"id": 1}]}])
def test_page_falls_back_to_other_formats(payload):
    items, count = NuvolaApi.page(payload)
    assert items == [{"id": 1}]
    assert count is None


BOARDS_URL = re.compile(re.escape(API_BASE + "/bacheche-digitali") + r"(\?.*)?$")
DOCS_URL = re.compile(re.escape(API_BASE + "/bacheche-digitali/7/documenti") + r"\?.*")


async def test_get_boards_asks_for_fields(api, mocked):
    mocked.get(BOARDS_URL, payload={"count": 1, "data": [{"id": 7, "nome": "Bacheca"}]})

    assert await api.get_boards(101) == [{"id": 7, "nome": "Bacheca"}]
    request = next(iter(mocked.requests.values()))[0]
    assert request.kwargs["params"]["fields"] == "id,nome"
    assert request.kwargs["params"]["contextAlunno"] == 101


async def test_get_board_documents_params(api, mocked):
    mocked.get(DOCS_URL, payload={"count": 117, "data": [{"id": 30}]})

    items, count = await api.get_board_documents(101, 7, 50)

    assert (items, count) == ([{"id": 30}], 117)
    params = next(iter(mocked.requests.values()))[0].kwargs["params"]
    assert params["limit"] == 50
    assert "offset" not in params
    assert params["orderBy[id]"] == "desc"
    assert "metadata{isRead}" in params["fields"]
    assert params["metadata"] == "count"


async def test_get_board_documents_offset(api, mocked):
    mocked.get(DOCS_URL, payload={"count": 450, "data": [{"id": 5}]})

    await api.get_board_documents(101, 7, 200, 200)

    params = next(iter(mocked.requests.values()))[0].kwargs["params"]
    assert params["offset"] == 200
    assert params["limit"] == 200


HOMEWORK_RANGE_URL = re.compile(
    re.escape(API_BASE + "/alunno/101/compito/elenco/30-11-2026/06-12-2026") + r".*"
)
LESSONS_RANGE_URL = re.compile(
    re.escape(API_BASE + "/alunno/101/argomento-lezione/elenco/27-11-2026/01-12-2026") + r".*"
)


async def test_get_homework_range_path(api, mocked):
    mocked.get(HOMEWORK_RANGE_URL, payload={"valori": [{"materia": "Italiano"}]})

    items = await api.get_homework_range(101, date(2026, 11, 30), date(2026, 12, 6))

    assert items == [{"materia": "Italiano"}]
    request = next(iter(mocked.requests.values()))[0]
    assert request.kwargs["params"] == {"contextAlunno": 101}


async def test_get_lessons_range_path(api, mocked):
    mocked.get(LESSONS_RANGE_URL, payload={"valori": [{"classe": "3A", "ore": []}]})

    blocks = await api.get_lessons_range(101, date(2026, 11, 27), date(2026, 12, 1))

    assert blocks == [{"classe": "3A", "ore": []}]


FILE_URL = re.compile(re.escape(API_BASE + "/alunno/101/eventi-classe/allegato/900") + r".*")


async def test_download_returns_content_and_type(api, mocked):
    mocked.get(FILE_URL, body=b"%PDF-1.4", headers={"Content-Type": "application/pdf"})
    content, mime = await api.download("/alunno/101/eventi-classe/allegato/900", 101)
    assert content == b"%PDF-1.4"
    assert mime == "application/pdf"


async def test_download_401_triggers_one_relogin(api, mocked):
    mocked.get(FILE_URL, status=401)
    mocked.get(FILE_URL, body=b"ok")
    content, _ = await api.download("/alunno/101/eventi-classe/allegato/900", 101)
    assert content == b"ok"
    api._login_unlocked.assert_awaited_once()


async def test_download_retry_uses_new_session(api, mocked):
    """Il rinnovo con il login web chiude la connessione: il secondo tentativo usa quella nuova."""
    old_session = await api._ensure_session()

    async def web_login():
        await old_session.close()
        api.session = None
        api._set_tokens(make_jwt("rinnovato"), None)

    api._login_unlocked = AsyncMock(side_effect=web_login)
    mocked.get(FILE_URL, status=401)
    mocked.get(FILE_URL, body=b"ok")
    content, _ = await api.download("/alunno/101/eventi-classe/allegato/900", 101)
    assert content == b"ok"
    assert api.session is not old_session


async def test_download_error_hides_body(api, mocked):
    mocked.get(FILE_URL, status=500, body="dati personali")
    with pytest.raises(NuvolaApiError, match="HTTP 500") as err:
        await api.download("/alunno/101/eventi-classe/allegato/900", 101)
    assert "dati personali" not in str(err.value)


async def test_download_refuses_huge_files(api, mocked, monkeypatch):
    monkeypatch.setattr("custom_components.nuvola.api.MAX_ATTACHMENT_BYTES", 4)
    mocked.get(FILE_URL, body=b"12345")
    with pytest.raises(NuvolaApiError, match="troppo grande"):
        await api.download("/alunno/101/eventi-classe/allegato/900", 101)


async def test_get_board_document_path(api, mocked):
    mocked.get(
        re.compile(re.escape(API_BASE + "/bacheche-digitali/7/documenti/31") + r".*"),
        payload={"id": 31, "allegati": [{"id": 900}]},
    )
    detail = await api.get_board_document(101, 7, 31)
    assert detail["allegati"] == [{"id": 900}]
