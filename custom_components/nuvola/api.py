from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
import time
from collections.abc import Callable
from datetime import date
from html import unescape
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlparse

from aiohttp import ClientResponseError, ClientSession, ClientTimeout, CookieJar
from yarl import URL

from .const import API_BASE, BASE_URL, MAX_ATTACHMENT_BYTES, REQUEST_TIMEOUT

_LOGGER = logging.getLogger(__name__)

# L'app ufficiale usa okhttp: lo stesso User-Agent evita trattamenti diversi.
APP_HEADERS = {"User-Agent": "okhttp/4.9.2", "Accept": "application/json"}
# Campi richiesti per i documenti delle bacheche (Nuvola risponde solo a quelli elencati).
BOARD_DOCUMENT_FIELDS = (
    "id,adesioneRichiesta,dataScadenzaAdesione,metadata{isRead},oggetto,nomeVoceTitolario,"
    "dataPubblicazione,dataArchiviazione,numeroRegistro,dataNumeroRegistro,logAbilitato"
)
# Il JWT dura 30 minuti; lo si rinnova con un minuto di anticipo.
DEFAULT_TOKEN_LIFETIME = 29 * 60
TOKEN_MARGIN = 60


COOKIE_PREFIX = "cookie:"


class NuvolaAuthError(Exception):
    """Authentication flow failure (not necessarily wrong credentials)."""


class NuvolaInvalidCredentials(NuvolaAuthError):
    """Nuvola explicitly rejected username/password."""


class NuvolaApiError(Exception):
    """Nuvola API error."""


class NuvolaApi:
    """Client di Nuvola.

    Due modi di accesso:
    - username e password (login "app", con il login "web" come ripiego);
    - SPID/CIE: `password` è None, si parte da un refresh token ottenuto una volta dal
      cookie di sessione del browser (`login_with_cookie`) e lo si rinnova da soli.
      `on_refresh_token` riceve ogni nuovo refresh token, per salvarlo.
    """

    def __init__(
        self,
        hass,
        username: str | None,
        password: str | None,
        *,
        refresh_token: str | None = None,
        on_refresh_token: Callable[[str], None] | None = None,
    ) -> None:
        self.hass = hass
        self.username = username
        self.password = password
        self.account_username: str | None = None
        self._on_refresh_token = on_refresh_token
        self.session: ClientSession | None = None
        self.jwt: str | None = None
        self._jwt_expires_at = 0.0
        self._refresh_token: str | None = refresh_token
        # Metodo di login che ha funzionato l'ultima volta: viene riprovato per primo.
        self._method: str | None = None
        self._login_lock = asyncio.Lock()

    async def _ensure_session(self) -> ClientSession:
        if self.session is None or self.session.closed:
            self.session = ClientSession(
                timeout=ClientTimeout(total=REQUEST_TIMEOUT),
                # Il cookie va inviato com'è, senza virgolette: il browser lo manda
                # così e Nuvola non riconosce i valori con / + = tra virgolette.
                cookie_jar=CookieJar(quote_cookie=False),
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
                    ),
                    "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
                },
            )
        return self.session

    async def close(self) -> None:
        if self.session and not self.session.closed:
            await self.session.close()
        self.session = None

    @staticmethod
    def _csrf(html: str) -> str:
        class _CsrfParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.value = None

            def handle_starttag(self, tag, attrs):
                if tag.lower() != "input":
                    return
                attrs = dict(attrs)
                if attrs.get("name") == "_csrf_token" and attrs.get("value"):
                    self.value = attrs["value"]

        parser = _CsrfParser()
        parser.feed(html)
        if parser.value:
            return str(parser.value)

        match = re.search(
            r"""name=["']_csrf_token["'][^>]*value=["']([^"']+)["']""",
            html,
            re.I,
        )
        if match:
            return match.group(1)

        match = re.search(
            r"""value=["']([^"']+)["'][^>]*name=["']_csrf_token["']""",
            html,
            re.I,
        )
        if match:
            return match.group(1)

        raise NuvolaAuthError("Token CSRF non trovato nella pagina di login.")

    @staticmethod
    def _token(value: Any) -> str:
        if isinstance(value, str) and value.startswith("ey"):
            return value
        if isinstance(value, dict):
            for key in ("token", "access_token", "jwt"):
                if isinstance(value.get(key), str):
                    return value[key]
        raise NuvolaAuthError("JWT Nuvola non trovato nella risposta.")

    @staticmethod
    def _parse_forms(
        page: str, base_url: str
    ) -> list[tuple[str, dict[str, str], str | None, str | None]]:
        """Return (action_url, inputs, username_key, password_key) for forms."""

        class _FormParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.forms: list[dict[str, Any]] = []
                self._current: dict[str, Any] | None = None

            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                tag = tag.lower()

                if tag == "form":
                    self._current = {
                        "action": attrs.get("action") or "",
                        "inputs": {},
                        "user": None,
                        "pass": None,
                    }
                    self.forms.append(self._current)

                elif tag == "input" and self._current is not None and attrs.get("name"):
                    name = attrs["name"]
                    input_type = (attrs.get("type") or "text").lower()
                    self._current["inputs"][name] = attrs.get("value") or ""

                    if (input_type == "password" or name == "password") and not self._current[
                        "pass"
                    ]:
                        self._current["pass"] = name
                    elif (
                        input_type in ("text", "email") or name == "username"
                    ) and not self._current["user"]:
                        self._current["user"] = name

            def handle_endtag(self, tag):
                if tag.lower() == "form":
                    self._current = None

        parser = _FormParser()
        parser.feed(page)

        return [
            (
                urljoin(base_url, form["action"]),
                form["inputs"],
                form["user"],
                form["pass"],
            )
            for form in parser.forms
        ]

    @staticmethod
    def _js_unescape(value: str) -> str:
        """Decode a JS/JSON string literal body."""

        def replace(match: re.Match) -> str:
            token = match.group(1)
            if len(token) == 3 and token[0] == "x":
                return chr(int(token[1:], 16))
            if len(token) == 5 and token[0] == "u":
                return chr(int(token[1:], 16))
            return {"n": "\n", "t": "\t", "r": "\r"}.get(token, token)

        return unescape(re.sub(r"\\(x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|.)", replace, value))

    @classmethod
    def _kc_value(cls, page: str, key: str) -> str | None:
        """Read a string value from the embedded Keycloak theme context."""

        match = re.search(
            r"""["']?"""
            + re.escape(key)
            + r"""["']?\]?\s*[:=]\s*"""
            + r"""(?:"((?:\\.|[^"\\])*)"|'((?:\\.|[^'\\])*)')""",
            page,
        )
        if not match:
            return None

        value = match.group(1) if match.group(1) is not None else match.group(2)
        return cls._js_unescape(value)

    @classmethod
    def _kc_form(
        cls, page: str, base_url: str
    ) -> tuple[str, dict[str, str], str | None, str | None] | None:
        """Describe a login form rendered by a JavaScript Keycloak theme."""

        action = cls._kc_value(page, "loginAction")
        if not action:
            return None

        page_id = cls._kc_value(page, "pageId") or "login.ftl"
        action = urljoin(base_url, action)

        # The current Nuvola theme reports "login"; older Keycloak themes
        # may report "login.ftl".
        if page_id in ("login.ftl", "login"):
            return action, {"credentialId": ""}, "username", "password"
        if page_id == "login-username.ftl":
            return action, {}, "username", None
        if page_id == "login-password.ftl":
            return action, {"credentialId": ""}, None, "password"

        return None

    @classmethod
    def _login_form(
        cls,
        page: str,
        base_url: str,
        allow_username_only: bool = False,
    ) -> tuple[str, dict[str, str], str | None, str | None] | None:
        """Find a login form in HTML or in Keycloak's embedded theme context."""

        forms = cls._parse_forms(page, base_url)

        for form in forms:
            if form[3]:
                return form

        if allow_username_only:
            for form in forms:
                if form[2]:
                    return form

        keycloak_form = cls._kc_form(page, base_url)
        if keycloak_form and (keycloak_form[3] or (allow_username_only and keycloak_form[2])):
            return keycloak_form

        return None

    @classmethod
    def _describe_page(cls, page: str, base_url: str) -> str:
        forms = cls._parse_forms(page, base_url)

        if not forms:
            title = re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S)
            scripts = re.findall(
                r"""<script[^>]*\ssrc=["']([^"']+)["']""",
                page,
                re.I,
            )
            return (
                "nessun form nella pagina "
                f"(titolo={title.group(1).strip()[:80] if title else None!r}, "
                f"pageId={cls._kc_value(page, 'pageId')!r}, "
                f"loginAction="
                f"{'sì' if cls._kc_value(page, 'loginAction') else 'no'}, "
                f"messaggio={cls._kc_value(page, 'summary')!r}, "
                f"script={[script[-50:] for script in scripts[:2]]}, "
                f"{len(page)} caratteri)"
            )

        return "form: " + " | ".join(
            f"{urlparse(action).path} campi={sorted(inputs)} utente={username} password={password}"
            for action, inputs, username, password in forms
        )

    # --- Autenticazione -----------------------------------------------------
    #
    # Ordine dei tentativi:
    #   1. JWT ancora valido
    #   2. rinnovo con refresh token (solo dopo un login "app")
    #   3. login "app": POST /login, come l'app ufficiale
    #   4. login "web": form Keycloak del sito, poi /login-from-web
    # Il metodo che funziona viene ricordato e riprovato per primo.

    async def login(self) -> None:
        """Esegue un nuovo login completo, provando entrambi i metodi."""
        async with self._login_lock:
            await self._login_unlocked()

    async def _ensure_token(self, rejected: str | None = None) -> None:
        """Garantisce un JWT valido. `rejected` è un JWT appena rifiutato con 401."""
        async with self._login_lock:
            if rejected is not None:
                if self.jwt and self.jwt != rejected:
                    return  # un'altra richiesta ha già rinnovato il token
                self.jwt = None
            elif self.jwt and time.time() < self._jwt_expires_at - TOKEN_MARGIN:
                return

            if self._refresh_token and await self._refresh():
                return
            await self._login_unlocked()

    @property
    def refresh_token(self) -> str | None:
        return self._refresh_token

    @property
    def uses_spid(self) -> bool:
        return self.password is None

    async def login_with_cookie(self, cookie: str) -> None:
        """Primo accesso SPID/CIE: scambia il cookie `nuvola` del browser con i token.

        Il cookie non viene conservato: dopo lo scambio basta il refresh token.
        """
        value = cookie.strip().strip(";").strip()
        if value.lower().startswith("nuvola="):
            value = value[len("nuvola=") :].strip()
        if not value or any(char in value for char in " ;\n\t"):
            raise NuvolaInvalidCredentials("Il valore del cookie non è valido.")

        async with self._login_lock:
            await self.close()
            session = await self._ensure_session()
            session.cookie_jar.update_cookies({"nuvola": value}, URL(BASE_URL))
            try:
                data = await self._exchange_web_session(session, invalid_is_credentials=True)
                self._store_web_tokens(data)
            except NuvolaAuthError:
                self._clear_tokens()
                raise
            except Exception as err:
                self._clear_tokens()
                raise NuvolaApiError(
                    f"Errore di rete durante l'autenticazione ({type(err).__name__})."
                ) from err
            finally:
                # Via il cookie dalla memoria: da qui in poi bastano i token.
                await self.close()
            self._method = "spid"

    async def _login_unlocked(self) -> None:
        if self.uses_spid:
            if self._refresh_token and await self._refresh():
                return
            raise NuvolaInvalidCredentials(
                "L'accesso con SPID/CIE è scaduto: serve un nuovo cookie dal browser."
            )
        methods = {"app": self._login_app, "web": self._login_web}
        order = ["web", "app"] if self._method == "web" else ["app", "web"]
        failures: dict[str, Exception] = {}

        for name in order:
            try:
                await methods[name]()
            except (NuvolaAuthError, NuvolaApiError) as err:
                _LOGGER.debug("Login %s non riuscito: %s", name, err)
                failures[name] = err
                continue

            if name != self._method:
                _LOGGER.info("Accesso a Nuvola riuscito con il login %s", name)
            self._method = name
            return

        self._clear_tokens()
        if all(isinstance(err, NuvolaInvalidCredentials) for err in failures.values()):
            raise NuvolaInvalidCredentials("Username o password non validi.")
        if not any(isinstance(err, NuvolaAuthError) for err in failures.values()):
            raise NuvolaApiError("Nuvola non raggiungibile durante l'autenticazione.")
        raise NuvolaAuthError("; ".join(f"login {name}: {err}" for name, err in failures.items()))

    async def _login_app(self) -> None:
        """Login come l'app ufficiale: restituisce JWT e refresh token."""
        session = await self._ensure_session()
        try:
            async with session.post(
                API_BASE + "/login",
                json={"username": self.username, "password": self.password},
                headers=APP_HEADERS,
            ) as resp:
                if resp.status in (400, 401):
                    raise NuvolaInvalidCredentials(f"credenziali rifiutate (HTTP {resp.status})")
                if resp.status >= 400:
                    raise NuvolaAuthError(f"HTTP {resp.status}")
                data = await resp.json(content_type=None)
        except NuvolaAuthError:
            raise
        except Exception as err:
            raise NuvolaApiError(f"errore di rete ({type(err).__name__})") from err

        refresh = data.get("refreshToken") if isinstance(data, dict) else None
        self._set_tokens(self._token(data), refresh)

    async def _refresh(self) -> bool:
        """Rinnova il JWT con il refresh token. False se non è possibile."""
        session = await self._ensure_session()
        if (self._refresh_token or "").startswith(COOKIE_PREFIX):
            return await self._refresh_with_cookie(session)
        try:
            async with session.post(
                API_BASE + "/refresh-token",
                # La risposta del login usa refreshToken, la richiesta refresh_token.
                json={"refresh_token": self._refresh_token},
                headers=APP_HEADERS,
            ) as resp:
                if resp.status >= 500 and self.uses_spid:
                    # Problema di Nuvola, non del token: lo si tiene per il prossimo giro.
                    raise NuvolaApiError(f"Rinnovo del token: HTTP {resp.status}.")
                if resp.status >= 400:
                    _LOGGER.debug("Rinnovo del token rifiutato (HTTP %s)", resp.status)
                    self._clear_tokens()
                    return False
                data = await resp.json(content_type=None)
            refresh = data.get("refreshToken") if isinstance(data, dict) else None
            self._set_tokens(self._token(data), refresh or self._refresh_token)
        except NuvolaApiError:
            raise
        except Exception as err:  # noqa: BLE001 - si ripiega sul login completo
            _LOGGER.debug("Rinnovo del token non riuscito: %s", type(err).__name__)
            if self.uses_spid:
                # Con SPID non c'è un login di ripiego: un errore di rete non deve
                # buttare via il refresh token e far chiedere un nuovo cookie.
                raise NuvolaApiError(
                    f"Errore di rete durante il rinnovo ({type(err).__name__})."
                ) from err
            self._clear_tokens()
            return False
        return True

    async def _refresh_with_cookie(self, session: ClientSession) -> bool:
        """Rinnovo quando si conserva il cookie di sessione al posto del refresh token."""
        cookie = (self._refresh_token or "")[len(COOKIE_PREFIX) :]
        session.cookie_jar.update_cookies({"nuvola": cookie}, URL(BASE_URL))
        try:
            data = await self._exchange_web_session(session)
        except NuvolaAuthError:
            self._clear_tokens()
            return False
        except Exception as err:
            raise NuvolaApiError(
                f"Errore di rete durante il rinnovo ({type(err).__name__})."
            ) from err
        fresh = self._session_cookie() or cookie
        self._set_tokens(self._token(data), COOKIE_PREFIX + fresh)
        return True

    def _set_tokens(self, jwt: str, refresh_token: str | None) -> None:
        changed = bool(refresh_token) and refresh_token != self._refresh_token
        self.jwt = jwt
        self._refresh_token = refresh_token
        self._jwt_expires_at = self._jwt_expiry(jwt)
        if changed and self._on_refresh_token is not None:
            self._on_refresh_token(refresh_token)

    def _store_web_tokens(self, data: Any) -> None:
        refresh = data.get("refreshToken") if isinstance(data, dict) else None
        if not refresh:
            # Nuvola non dà il refresh token: si tiene il cookie di sessione, che al
            # rinnovo viene scambiato di nuovo (e aggiornato se Nuvola lo ruota).
            cookie = self._session_cookie()
            if cookie:
                refresh = COOKIE_PREFIX + cookie
        if isinstance(data, dict) and isinstance(data.get("username"), str):
            self.account_username = data["username"]
        self._set_tokens(self._token(data), refresh)

    def _session_cookie(self) -> str | None:
        if self.session is None:
            return None
        morsel = self.session.cookie_jar.filter_cookies(URL(BASE_URL)).get("nuvola")
        return morsel.value if morsel else None

    def _clear_tokens(self) -> None:
        self.jwt = None
        self._refresh_token = None
        self._jwt_expires_at = 0.0

    @staticmethod
    def _jwt_expiry(jwt: str) -> float:
        """Scadenza letta dal campo exp del JWT (senza verificarne la firma)."""
        try:
            payload = jwt.split(".")[1]
            payload += "=" * (-len(payload) % 4)
            return float(json.loads(base64.urlsafe_b64decode(payload))["exp"])
        except (IndexError, KeyError, TypeError, ValueError):
            return time.time() + DEFAULT_TOKEN_LIFETIME

    async def _login_web(self) -> None:
        """Login web: form Keycloak, poi scambio della sessione con il JWT."""
        # OIDC state is bound to the session cookies.
        await self.close()
        session = await self._ensure_session()
        html_headers = {
            "Accept": "text/html,application/xhtml+xml",
        }

        try:
            candidates = [
                BASE_URL + "/login",
                BASE_URL + "/connect/authentication-service",
            ]
            form = None
            diagnostics = ""
            tried: list[str] = []
            index = 0

            while index < len(candidates) and index < 6:
                url = candidates[index]
                index += 1

                async with session.get(
                    url,
                    headers=html_headers,
                ) as resp:
                    page = await resp.text()
                    login_url = str(resp.url)

                    # Log only the host and path: OIDC URLs may contain
                    # temporary state or session parameters.
                    _LOGGER.debug(
                        "login step %s: HTTP %s, URL finale=%s%s",
                        urlparse(url).path,
                        resp.status,
                        urlparse(login_url).netloc,
                        urlparse(login_url).path,
                    )
                    tried.append(
                        f"{resp.status} {urlparse(login_url).netloc}{urlparse(login_url).path}"
                    )

                    if resp.status >= 400:
                        continue

                form = self._login_form(
                    page,
                    login_url,
                    allow_username_only=True,
                )
                if form is not None:
                    break

                diagnostics = self._describe_page(page, login_url)

                # Find a link that starts the OIDC flow.
                for href in re.findall(
                    r"""href=["']([^"']*(?:/connect/|openid-connect/auth)[^"']*)["']""",
                    page,
                ):
                    link = urljoin(login_url, unescape(href))
                    if link not in candidates:
                        candidates.insert(index, link)

            if form is None:
                raise NuvolaAuthError(
                    "Form di login non trovato (provato: "
                    + "; ".join(tried)
                    + f"). Ultima pagina, {diagnostics}."
                )

            action, fields, user_key, pass_key = form

            # Submit the Keycloak form, allowing username-first flows.
            submitted_password = False
            reached_nuvola = False

            for _step in range(4):
                payload = dict(fields)

                if user_key:
                    payload[user_key] = self.username

                if pass_key:
                    payload[pass_key] = self.password
                    submitted_password = True

                async with session.post(
                    action,
                    data=payload,
                    headers=html_headers,
                ) as resp:
                    body = await resp.text()
                    final_url = str(resp.url)

                    _LOGGER.debug(
                        "invio form (campi=%s): HTTP %s, URL finale=%s%s",
                        sorted(payload),
                        resp.status,
                        urlparse(final_url).netloc,
                        urlparse(final_url).path,
                    )

                    if urlparse(final_url).netloc == urlparse(BASE_URL).netloc:
                        if resp.status >= 400:
                            raise NuvolaAuthError(
                                f"Ritorno da Keycloak fallito (HTTP {resp.status})."
                            )
                        reached_nuvola = True
                        break

                if 'name="otp"' in body:
                    raise NuvolaAuthError("Nuvola richiede un codice OTP (non supportato).")

                next_form = self._login_form(
                    body,
                    final_url,
                    allow_username_only=True,
                )
                if next_form is None:
                    raise NuvolaAuthError(
                        "Keycloak richiede un passaggio aggiuntivo: "
                        + self._describe_page(body, final_url)
                        + "."
                    )

                action, fields, user_key, pass_key = next_form

                if pass_key and submitted_password:
                    raise NuvolaInvalidCredentials("Username o password non validi.")

                if not pass_key and user_key:
                    raise NuvolaInvalidCredentials("Username non riconosciuto o non valido.")

            if not reached_nuvola:
                raise NuvolaAuthError("Troppi passaggi di login su Keycloak.")

            # Exchange the authenticated web session for the API JWT.
            data = await self._exchange_web_session(session)
            self._store_web_tokens(data)

        except NuvolaAuthError:
            self.jwt = None
            raise
        except Exception as err:
            self.jwt = None
            raise NuvolaApiError(
                f"Errore di rete durante l'autenticazione ({type(err).__name__})."
            ) from err

    async def _exchange_web_session(
        self, session: ClientSession, *, invalid_is_credentials: bool = False
    ) -> Any:
        """Scambia la sessione web (cookie) con JWT e refresh token."""
        async with session.get(
            API_BASE + "/login-from-web",
            headers={"Accept": "application/json"},
        ) as resp:
            _LOGGER.debug(
                "login-from-web: HTTP %s, Content-Type=%s",
                resp.status,
                resp.headers.get("Content-Type"),
            )
            if resp.status in (401, 403):
                if invalid_is_credentials:
                    raise NuvolaInvalidCredentials(
                        "Cookie non valido o sessione scaduta: rifai il login nel browser."
                    )
                raise NuvolaAuthError(
                    f"login-from-web: sessione non autorizzata (HTTP {resp.status})."
                )
            if resp.status >= 400:
                raise NuvolaAuthError(f"login-from-web: HTTP {resp.status}.")
            raw = (await resp.text()).strip()
        try:
            return json.loads(raw)
        except ValueError:
            return raw

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        retry_auth: bool = True,
    ) -> Any:
        await self._ensure_token()
        jwt = self.jwt

        session = await self._ensure_session()
        headers = {"Authorization": f"Bearer {jwt}"}

        try:
            async with session.request(
                method,
                API_BASE + path,
                params=params,
                headers=headers,
            ) as resp:
                if resp.status == 401 and retry_auth:
                    await self._ensure_token(rejected=jwt)
                    return await self._request(
                        method,
                        path,
                        params=params,
                        retry_auth=False,
                    )

                if resp.status == 403:
                    raise NuvolaApiError("Nuvola ha negato l'accesso alla risorsa.")

                if resp.status == 404:
                    raise NuvolaApiError(f"Risorsa Nuvola non trovata: {path}")

                if resp.status >= 400:
                    # Avoid logging or displaying the response body: it may
                    # contain personal or session information.
                    raise NuvolaApiError(f"Nuvola HTTP {resp.status} su {path}.")

                return await resp.json(content_type=None)

        except (NuvolaAuthError, NuvolaApiError):
            raise
        except ClientResponseError as err:
            raise NuvolaApiError(f"Errore HTTP durante la richiesta ({err.status}).") from err
        except Exception as err:
            raise NuvolaApiError(f"Errore di rete su {path} ({type(err).__name__}).") from err

    async def download(self, path: str, student_id: int) -> tuple[bytes, str | None]:
        """Scarica un file (allegato o documento): contenuto e tipo.

        Come le altre richieste, mai il contenuto nei messaggi d'errore. I file troppo grandi
        si rifiutano: un allegato di scuola non supera qualche megabyte.
        """
        await self._ensure_token()
        jwt = self.jwt
        try:
            async with self._get_file(await self._ensure_session(), path, student_id, jwt) as resp:
                if resp.status != 401:
                    return await self._file(resp, path)
            # Il rinnovo può passare dal login web, che chiude e sostituisce la connessione:
            # il secondo tentativo usa quella nuova.
            await self._ensure_token(rejected=jwt)
            session = await self._ensure_session()
            async with self._get_file(session, path, student_id, self.jwt) as retry:
                return await self._file(retry, path)
        except (NuvolaAuthError, NuvolaApiError):
            raise
        except Exception as err:
            raise NuvolaApiError(f"Errore di rete su {path} ({type(err).__name__}).") from err

    @staticmethod
    def _get_file(session: ClientSession, path: str, student_id: int, jwt: str | None):
        return session.get(
            API_BASE + path,
            params={"contextAlunno": student_id},
            headers={"Authorization": f"Bearer {jwt}", "Accept": "*/*"},
            timeout=ClientTimeout(total=120),
        )

    @staticmethod
    async def _file(resp, path: str) -> tuple[bytes, str | None]:
        if resp.status >= 400:
            raise NuvolaApiError(f"Nuvola HTTP {resp.status} su {path}.")
        if (resp.content_length or 0) > MAX_ATTACHMENT_BYTES:
            raise NuvolaApiError(f"File troppo grande su {path}.")
        # read(n) restituisce solo quello che è già arrivato: si legge a blocchi fino alla fine.
        content = bytearray()
        async for chunk in resp.content.iter_chunked(64 * 1024):
            content.extend(chunk)
            if len(content) > MAX_ATTACHMENT_BYTES:
                raise NuvolaApiError(f"File troppo grande su {path}.")
        return bytes(content), resp.headers.get("Content-Type")

    async def get_board_document(
        self, student_id: int, board_id: int, document_id: int
    ) -> dict[str, Any]:
        """Dettaglio di un documento di bacheca: qui ci sono gli allegati (l'elenco non li ha)."""
        payload = await self._request(
            "GET",
            f"/bacheche-digitali/{board_id}/documenti/{document_id}",
            params={"contextAlunno": student_id, "enumSerializationMethod": "object"},
        )
        return payload if isinstance(payload, dict) else {}

    @staticmethod
    def values(payload: Any) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]

        if isinstance(payload, dict):
            value = payload.get("valori")
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
            if isinstance(value, dict):
                return [value]

        return []

    @classmethod
    def page(cls, payload: Any) -> tuple[list[dict[str, Any]], int | None]:
        """Legge le risposte {count, data} (bacheche): (elementi, totale)."""
        if isinstance(payload, dict) and isinstance(payload.get("data"), list):
            count = payload.get("count")
            items = [item for item in payload["data"] if isinstance(item, dict)]
            return items, count if isinstance(count, int) else None
        return cls.values(payload), None

    async def get_boards(self, student_id: int) -> list[dict[str, Any]]:
        items, _ = self.page(
            await self._request(
                "GET",
                "/bacheche-digitali",
                params={
                    "contextAlunno": student_id,
                    # Senza "fields" Nuvola risponde con un elenco vuoto.
                    "fields": "id,nome",
                    "metadata": "count",
                    "limit": 25,
                    "enumSerializationMethod": "object",
                },
            )
        )
        return items

    async def get_board_documents(
        self, student_id: int, board_id: int, limit: int, offset: int = 0
    ) -> tuple[list[dict[str, Any]], int | None]:
        params: dict[str, Any] = {
            "contextAlunno": student_id,
            "fields": BOARD_DOCUMENT_FIELDS,
            "metadata": "count",
            "limit": limit,
            "orderBy[id]": "desc",
            "enumSerializationMethod": "object",
        }
        if offset:
            params["offset"] = offset
        return self.page(
            await self._request("GET", f"/bacheche-digitali/{board_id}/documenti", params=params)
        )

    async def get_students(self) -> list[dict[str, Any]]:
        return self.values(await self._request("GET", "/alunni"))

    async def get_periods(self, student_id: int) -> list[dict[str, Any]]:
        return self.values(
            await self._request(
                "GET",
                f"/alunno/{student_id}/frazioni-temporali",
                params={"contextAlunno": student_id},
            )
        )

    async def get_votes(self, student_id: int) -> list[dict[str, Any]]:
        return self.values(
            await self._request(
                "GET",
                f"/alunno/{student_id}/voti",
                params={"contextAlunno": student_id},
            )
        )

    async def get_subject_votes(
        self,
        student_id: int,
        period_id: int,
    ) -> list[dict[str, Any]]:
        return self.values(
            await self._request(
                "GET",
                f"/alunno/{student_id}/frazione-temporale/{period_id}/voti/materie",
                params={"contextAlunno": student_id},
            )
        )

    async def get_absences(self, student_id: int) -> list[dict[str, Any]]:
        return self.values(
            await self._request(
                "GET",
                f"/alunno/{student_id}/assenze",
                params={"contextAlunno": student_id, "limit": 500},
            )
        )

    async def get_notes(self, student_id: int) -> list[dict[str, Any]]:
        return self.values(
            await self._request(
                "GET",
                f"/alunno/{student_id}/note",
                params={"contextAlunno": student_id, "limit": 200},
            )
        )

    async def get_report_documents(self, student_id: int) -> list[dict[str, Any]]:
        """Documenti di scrutinio (pagelle, certificazioni...), a gruppi.

        Ogni gruppo ha `nome` e `documenti`; ogni documento `id`, `nome`, `tipo` e `spiegazione`.
        """
        return self.values(
            await self._request(
                "GET",
                f"/alunno/{student_id}/scrutinio/documenti",
                params={"contextAlunno": student_id},
            )
        )

    async def get_notification_count(self, student_id: int) -> int:
        payload = await self._request(
            "GET",
            f"/alunno/{student_id}/notifiche/conteggio",
            params={"contextAlunno": student_id},
        )

        if isinstance(payload, dict):
            for key in ("count", "conteggio", "numero"):
                try:
                    return int(payload[key])
                except (KeyError, TypeError, ValueError):
                    pass

        return 0

    async def get_homework_range(
        self, student_id: int, start: date, end: date
    ) -> list[dict[str, Any]]:
        """Compiti con consegna tra due date, estremi inclusi (al massimo 16 giorni)."""
        return self.values(
            await self._request(
                "GET",
                f"/alunno/{student_id}/compito/elenco/{start:%d-%m-%Y}/{end:%d-%m-%Y}",
                params={"contextAlunno": student_id},
            )
        )

    async def get_events(
        self,
        student_id: int,
        endpoint: str,
    ) -> list[dict[str, Any]]:
        return self.values(
            await self._request(
                "GET",
                f"/alunno/{student_id}/{endpoint}",
                params={"contextAlunno": student_id},
            )
        )

    async def get_lessons_range(
        self, student_id: int, start: date, end: date
    ) -> list[dict[str, Any]]:
        """Argomenti delle lezioni tra due date, estremi inclusi (al massimo 16 giorni)."""
        return self.values(
            await self._request(
                "GET",
                f"/alunno/{student_id}/argomento-lezione/elenco/{start:%d-%m-%Y}/{end:%d-%m-%Y}",
                params={"contextAlunno": student_id},
            )
        )

    async def get_payments(self, student_id: int) -> list[dict[str, Any]]:
        return self.values(
            await self._request(
                "GET",
                f"/alunno/{student_id}/pagamenti",
                params={"contextAlunno": student_id},
            )
        )
