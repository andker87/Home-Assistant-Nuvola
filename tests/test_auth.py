"""Test della catena di autenticazione: login app, refresh token e fallback web."""

from __future__ import annotations

import time
from unittest.mock import AsyncMock

import pytest
from aioresponses import aioresponses

from custom_components.nuvola.api import (
    NuvolaApi,
    NuvolaApiError,
    NuvolaAuthError,
    NuvolaInvalidCredentials,
)
from custom_components.nuvola.const import API_BASE, BASE_URL

from .test_api import make_jwt

LOGIN_URL = API_BASE + "/login"
REFRESH_URL = API_BASE + "/refresh-token"
STUDENTS_URL = API_BASE + "/alunni"
WEB_LOGIN_PAGE = BASE_URL + "/login"
WEB_FORM_ACTION = BASE_URL + "/login_check"
LOGIN_FROM_WEB = API_BASE + "/login-from-web"

KEYCLOAK_FORM = f"""
<html><body>
<form action="{WEB_FORM_ACTION}" method="post">
  <input type="hidden" name="_csrf_token" value="csrf123">
  <input type="text" name="username">
  <input type="password" name="password">
</form>
</body></html>
"""


@pytest.fixture
async def api(hass):
    client = NuvolaApi(hass, "genitore", "segreta")
    yield client
    await client.close()


@pytest.fixture
def mocked():
    with aioresponses() as m:
        yield m


def _posts(mocked, url: str) -> list:
    return [
        call
        for (method, req_url), calls in mocked.requests.items()
        if method == "POST" and str(req_url) == url
        for call in calls
    ]


# --- Login app ---------------------------------------------------------------


async def test_app_login_is_tried_first(api, mocked):
    jwt = make_jwt("app")
    mocked.post(LOGIN_URL, payload={"token": jwt, "refreshToken": "rt-1"})
    mocked.get(STUDENTS_URL, payload=[{"id": 101}])

    assert await api.get_students() == [{"id": 101}]
    assert api.jwt == jwt
    assert api._method == "app"

    (call,) = _posts(mocked, LOGIN_URL)
    assert call.kwargs["json"] == {"username": "genitore", "password": "segreta"}
    assert call.kwargs["headers"]["User-Agent"].startswith("okhttp")


async def test_jwt_expiry_is_read_from_token(api, mocked):
    mocked.post(LOGIN_URL, payload={"token": make_jwt("app", expires_in=600)})

    await api.login()
    assert 590 < api._jwt_expires_at - time.time() <= 600


async def test_jwt_without_exp_gets_default_lifetime(api, mocked):
    mocked.post(LOGIN_URL, payload={"token": "eyNONUNJWT"})

    await api.login()
    assert 25 * 60 < api._jwt_expires_at - time.time() <= 29 * 60


# --- Refresh token -------------------------------------------------------------


async def test_expired_token_is_refreshed_without_full_login(api, mocked):
    api._set_tokens(make_jwt("vecchio", expires_in=10), "rt-1")
    new_jwt = make_jwt("rinnovato")
    mocked.post(REFRESH_URL, payload={"token": new_jwt, "refreshToken": "rt-2"})
    mocked.get(STUDENTS_URL, payload=[])

    await api.get_students()

    assert api.jwt == new_jwt
    assert api._refresh_token == "rt-2"
    (call,) = _posts(mocked, REFRESH_URL)
    # la richiesta usa refresh_token (snake_case), la risposta refreshToken
    assert call.kwargs["json"] == {"refresh_token": "rt-1"}
    assert _posts(mocked, LOGIN_URL) == []


async def test_refresh_keeps_old_refresh_token_if_not_rotated(api, mocked):
    api._set_tokens(make_jwt("vecchio", expires_in=10), "rt-1")
    mocked.post(REFRESH_URL, payload={"token": make_jwt("rinnovato")})
    mocked.get(STUDENTS_URL, payload=[])

    await api.get_students()
    assert api._refresh_token == "rt-1"


async def test_failed_refresh_falls_back_to_login(api, mocked):
    api._set_tokens(make_jwt("vecchio", expires_in=10), "rt-revocato")
    mocked.post(REFRESH_URL, status=401)
    mocked.post(LOGIN_URL, payload={"token": make_jwt("nuovo"), "refreshToken": "rt-3"})
    mocked.get(STUDENTS_URL, payload=[])

    await api.get_students()
    assert api._refresh_token == "rt-3"


async def test_401_uses_refresh_token(api, mocked):
    api._set_tokens(make_jwt("revocato"), "rt-1")
    mocked.get(STUDENTS_URL, status=401)
    mocked.post(REFRESH_URL, payload={"token": make_jwt("rinnovato")})
    mocked.get(STUDENTS_URL, payload=[{"id": 1}])

    assert await api.get_students() == [{"id": 1}]
    assert _posts(mocked, LOGIN_URL) == []


async def test_concurrent_401_renews_only_once(api, mocked):
    """Due studenti che ricevono 401 insieme non devono fare due rinnovi."""
    old = make_jwt("revocato")
    api._set_tokens(old, "rt-1")
    api._refresh = AsyncMock(side_effect=lambda: api._set_tokens(make_jwt("nuovo"), "rt-2") or True)

    await api._ensure_token(rejected=old)
    await api._ensure_token(rejected=old)

    api._refresh.assert_awaited_once()


# --- Fallback sul login web ----------------------------------------------------


async def test_web_login_used_when_app_login_unavailable(api, mocked):
    mocked.post(LOGIN_URL, status=404)
    mocked.get(WEB_LOGIN_PAGE, body=KEYCLOAK_FORM)
    mocked.post(WEB_FORM_ACTION, body="<html>ok</html>")
    web_jwt = make_jwt("web")
    mocked.get(LOGIN_FROM_WEB, payload={"token": web_jwt})

    await api.login()

    assert api.jwt == web_jwt
    assert api._method == "web"
    assert api._refresh_token is None
    (form,) = _posts(mocked, WEB_FORM_ACTION)
    assert form.kwargs["data"]["username"] == "genitore"
    assert form.kwargs["data"]["password"] == "segreta"
    assert form.kwargs["data"]["_csrf_token"] == "csrf123"


async def test_working_method_is_tried_first_next_time(api):
    api._login_app = AsyncMock(side_effect=NuvolaAuthError("HTTP 404"))
    api._login_web = AsyncMock(side_effect=lambda: api._set_tokens(make_jwt("web"), None))

    await api.login()
    await api.login()

    # il secondo login va direttamente sul web, senza riprovare l'app
    assert api._login_app.await_count == 1
    assert api._login_web.await_count == 2


async def test_app_401_still_tries_web(api):
    """Il 401 dell'app può dipendere dalla scuola: si prova comunque il web."""
    api._login_app = AsyncMock(side_effect=NuvolaInvalidCredentials("HTTP 401"))
    api._login_web = AsyncMock(side_effect=lambda: api._set_tokens(make_jwt("web"), None))

    await api.login()
    assert api._method == "web"


# --- Errori finali -------------------------------------------------------------


async def test_both_reject_credentials(api):
    api._login_app = AsyncMock(side_effect=NuvolaInvalidCredentials("HTTP 401"))
    api._login_web = AsyncMock(side_effect=NuvolaInvalidCredentials("password errata"))

    with pytest.raises(NuvolaInvalidCredentials):
        await api.login()
    assert api.jwt is None


async def test_network_down_is_api_error(api):
    api._login_app = AsyncMock(side_effect=NuvolaApiError("errore di rete"))
    api._login_web = AsyncMock(side_effect=NuvolaApiError("errore di rete"))

    with pytest.raises(NuvolaApiError):
        await api.login()


async def test_mixed_failures_report_both_methods(api):
    api._login_app = AsyncMock(side_effect=NuvolaAuthError("HTTP 403"))
    api._login_web = AsyncMock(side_effect=NuvolaAuthError("form non trovato"))

    with pytest.raises(NuvolaAuthError, match="login app: HTTP 403; login web: form non trovato"):
        await api.login()


async def test_app_network_error_is_wrapped(api, mocked):
    mocked.post(LOGIN_URL, exception=TimeoutError())

    with pytest.raises(NuvolaApiError, match="TimeoutError"):
        await api._login_app()
