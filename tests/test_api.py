"""Test del client API: parsing delle risposte e gestione degli errori HTTP."""

from __future__ import annotations

import re
from unittest.mock import AsyncMock

import pytest
from aioresponses import aioresponses

from custom_components.nuvola.api import NuvolaApi, NuvolaApiError, NuvolaAuthError
from custom_components.nuvola.const import API_BASE

STUDENTS_URL = API_BASE + "/alunni"
COUNT_URL = re.compile(re.escape(API_BASE + "/alunno/101/notifiche/conteggio") + r".*")


@pytest.fixture
async def api(hass):
    """Client già autenticato: il login web viene sostituito da un mock."""
    client = NuvolaApi(hass, "utente", "password")
    client.jwt = "ey.token.iniziale"
    client.login = AsyncMock()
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
    api.jwt = None

    async def fake_login():
        api.jwt = "ey.nuovo"

    api.login.side_effect = fake_login
    mocked.get(STUDENTS_URL, payload=[])

    await api.get_students()
    api.login.assert_awaited_once()


async def test_401_triggers_one_relogin(api, mocked):
    async def fake_login():
        api.jwt = "ey.rinnovato"

    api.login.side_effect = fake_login
    mocked.get(STUDENTS_URL, status=401)
    mocked.get(STUDENTS_URL, payload=[{"id": 101}])

    assert await api.get_students() == [{"id": 101}]
    api.login.assert_awaited_once()


async def test_repeated_401_does_not_loop(api, mocked):
    async def fake_login():
        api.jwt = "ey.rinnovato"

    api.login.side_effect = fake_login
    mocked.get(STUDENTS_URL, status=401)
    mocked.get(STUDENTS_URL, status=401)

    with pytest.raises(NuvolaApiError, match="HTTP 401"):
        await api.get_students()
    api.login.assert_awaited_once()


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
