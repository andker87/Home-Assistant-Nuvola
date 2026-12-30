"""Accesso con SPID/CIE: cookie del browser scambiato una volta, poi solo refresh token."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from aioresponses import aioresponses
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nuvola.api import (
    NuvolaApi,
    NuvolaApiError,
    NuvolaInvalidCredentials,
)
from custom_components.nuvola.const import API_BASE, CONF_STUDENT_IDS, DOMAIN

from .conftest import TODAY
from .test_api import make_jwt

LOGIN_FROM_WEB = API_BASE + "/login-from-web"
REFRESH_URL = API_BASE + "/refresh-token"
STUDENTS_URL = API_BASE + "/alunni"

SPID_DATA = {
    "auth": "spid",
    "username": "genitore.spid",
    "refresh_token": "rt-salvato",
    CONF_STUDENT_IDS: [101, 102],
}


@pytest.fixture
def mocked():
    with aioresponses() as m:
        yield m


# --- API -----------------------------------------------------------------------


@pytest.mark.parametrize("cookie", ["abc123", "nuvola=abc123", " nuvola=abc123; "])
async def test_cookie_is_exchanged_for_tokens(hass, mocked, cookie):
    jwt = make_jwt("spid")
    mocked.get(
        LOGIN_FROM_WEB,
        payload={"token": jwt, "refreshToken": "rt-1", "username": "genitore.spid"},
    )
    api = NuvolaApi(hass, None, None)

    await api.login_with_cookie(cookie)

    assert api.jwt == jwt
    assert api.refresh_token == "rt-1"
    assert api.account_username == "genitore.spid"
    assert api.uses_spid
    # il cookie non resta in memoria: la sessione HTTP è stata chiusa
    assert api.session is None or api.session.closed
    await api.close()


@pytest.mark.parametrize("cookie", ["", "nuvola=", "due parole", "a;b"])
async def test_malformed_cookie_is_rejected(hass, cookie):
    api = NuvolaApi(hass, None, None)
    with pytest.raises(NuvolaInvalidCredentials):
        await api.login_with_cookie(cookie)


async def test_expired_cookie_is_invalid_credentials(hass, mocked):
    mocked.get(LOGIN_FROM_WEB, status=401)
    api = NuvolaApi(hass, None, None)
    with pytest.raises(NuvolaInvalidCredentials):
        await api.login_with_cookie("scaduto")
    assert api.refresh_token is None
    await api.close()


async def test_spid_renews_with_refresh_token_and_reports_it(hass, mocked):
    saved: list[str] = []
    mocked.post(REFRESH_URL, payload={"token": make_jwt("nuovo"), "refreshToken": "rt-2"})
    mocked.get(STUDENTS_URL, payload=[])
    api = NuvolaApi(
        hass, "genitore.spid", None, refresh_token="rt-1", on_refresh_token=saved.append
    )

    await api.get_students()

    assert api.refresh_token == "rt-2"
    assert saved == ["rt-2"]
    await api.close()


async def test_spid_rejected_refresh_asks_for_new_cookie(hass, mocked):
    mocked.post(REFRESH_URL, status=401)
    api = NuvolaApi(hass, "genitore.spid", None, refresh_token="rt-revocato")
    with pytest.raises(NuvolaInvalidCredentials):
        await api.get_students()
    await api.close()


@pytest.mark.parametrize("failure", ["server", "network"])
async def test_spid_temporary_problem_keeps_refresh_token(hass, mocked, failure):
    if failure == "server":
        mocked.post(REFRESH_URL, status=503)
    else:
        mocked.post(REFRESH_URL, exception=TimeoutError())
    api = NuvolaApi(hass, "genitore.spid", None, refresh_token="rt-buono")

    with pytest.raises(NuvolaApiError):
        await api.get_students()
    # nessuna richiesta di un nuovo cookie per un problema passeggero
    assert api.refresh_token == "rt-buono"
    await api.close()


# --- Configurazione ---------------------------------------------------------------


@pytest.fixture
def no_setup(monkeypatch):
    async def _ok(hass, entry):
        return True

    monkeypatch.setattr("custom_components.nuvola.async_setup_entry", _ok)


async def _spid_flow(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "spid"}
    )


async def test_spid_config_flow_creates_entry(hass: HomeAssistant, mock_api, no_setup):
    mock_api.login_with_cookie = AsyncMock()
    mock_api.account_username = "genitore.spid"
    mock_api.refresh_token = "rt-1"

    result = await _spid_flow(hass)
    assert result["step_id"] == "spid"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"cookie": "abc"})
    assert result["step_id"] == "students"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_STUDENT_IDS: ["101", "102"]}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        "auth": "spid",
        "username": "genitore.spid",
        "refresh_token": "rt-1",
        CONF_STUDENT_IDS: [101, 102],
    }
    assert "cookie" not in result["data"]  # il cookie non viene mai salvato
    mock_api.login_with_cookie.assert_awaited_once_with("abc")


async def test_spid_config_flow_bad_cookie(hass: HomeAssistant, mock_api, no_setup):
    mock_api.login_with_cookie = AsyncMock(side_effect=NuvolaInvalidCredentials("no"))
    result = await _spid_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"cookie": "x"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_cookie"}


# --- Avvio e riautenticazione ------------------------------------------------------


@pytest.fixture
def _today(freezer):
    freezer.move_to(f"{TODAY} 08:00:00")


async def _setup_spid(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, data=SPID_DATA, unique_id="genitore.spid", version=2)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_spid_entry_starts_from_saved_refresh_token(hass, mock_api, _today):
    with patch("custom_components.nuvola.NuvolaApi", return_value=mock_api) as factory:
        entry = await _setup_spid(hass)

    assert entry.state is ConfigEntryState.LOADED
    args, kwargs = factory.call_args
    assert args[1:] == ("genitore.spid", None)
    assert kwargs["refresh_token"] == "rt-salvato"

    # un refresh token nuovo viene salvato subito nella configurazione
    kwargs["on_refresh_token"]("rt-nuovo")
    assert entry.data["refresh_token"] == "rt-nuovo"
    assert entry.data["username"] == "genitore.spid"


async def test_spid_expired_asks_for_new_cookie(hass, mock_api, _today):
    entry = await _setup_spid(hass)
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_spid"

    mock_api.login_with_cookie = AsyncMock()
    mock_api.account_username = "genitore.spid"
    mock_api.refresh_token = "rt-da-cookie"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"cookie": "nuovo"})
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data["refresh_token"] == "rt-da-cookie"


async def test_spid_reauth_refuses_other_account(hass, mock_api, _today):
    entry = await _setup_spid(hass)
    result = await entry.start_reauth_flow(hass)

    mock_api.login_with_cookie = AsyncMock()
    mock_api.account_username = "altra.persona"
    mock_api.refresh_token = "rt-altro"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"cookie": "x"})

    assert result["errors"] == {"base": "wrong_account"}
    assert entry.data["refresh_token"] == "rt-salvato"


async def test_cookie_is_hidden_while_typing(hass: HomeAssistant, mock_api, no_setup):
    result = await _spid_flow(hass)
    assert result["data_schema"].schema["cookie"].config["type"] == "password"


async def test_cookie_sent_without_quotes():
    """Il cookie con / + = va inviato senza virgolette, come fa il browser."""
    from yarl import URL

    from custom_components.nuvola.api import NuvolaApi

    api = NuvolaApi.__new__(NuvolaApi)
    api.session = None
    session = await api._ensure_session()
    try:
        session.cookie_jar.update_cookies(
            {"nuvola": "abc/def+ghi=="}, URL("https://nuvola.madisoft.it")
        )
        sent = session.cookie_jar.filter_cookies(
            URL("https://nuvola.madisoft.it/api-studente/v1/login-from-web")
        )
        assert sent["nuvola"].coded_value == "abc/def+ghi=="
    finally:
        await session.close()


async def test_without_refresh_token_cookie_is_kept():
    """Se Nuvola non dà il refresh token, si conserva il cookie di sessione."""
    from yarl import URL

    from custom_components.nuvola.api import COOKIE_PREFIX, NuvolaApi

    api = NuvolaApi.__new__(NuvolaApi)
    api.session = None
    api._refresh_token = None
    api._on_refresh_token = None
    api.jwt = None
    api._jwt_expires_at = 0.0
    api.account_username = None
    session = await api._ensure_session()
    try:
        session.cookie_jar.update_cookies({"nuvola": "abc123"}, URL("https://nuvola.madisoft.it"))
        api._store_web_tokens({"token": "a.b.c", "username": "x"})
        assert api._refresh_token == COOKIE_PREFIX + "abc123"
    finally:
        await session.close()
