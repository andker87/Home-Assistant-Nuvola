from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from .api import (
    NuvolaApi,
    NuvolaApiError,
    NuvolaAuthError,
    NuvolaInvalidCredentials,
)
from .const import (
    CONF_BOARD_DOCUMENTS,
    CONF_HIDDEN_SUBJECTS,
    CONF_HOMEWORK_DAYS,
    CONF_PASSWORD,
    CONF_STUDENT_IDS,
    CONF_USERNAME,
    DEFAULT_BOARD_DOCUMENTS,
    DEFAULT_HOMEWORK_DAYS,
    DOMAIN,
    MAX_BOARD_DOCUMENTS,
    MAX_HOMEWORK_DAYS,
    MAX_STUDENTS,
    MIN_BOARD_DOCUMENTS,
    MIN_HOMEWORK_DAYS,
)

# Password e cookie non si vedono mentre si scrivono.
SECRET_FIELD = selector.TextSelector(
    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
)


class NuvolaConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 2

    def __init__(self) -> None:
        self._username = ""
        self._password = ""
        self._students: list[dict[str, Any]] = []

    async def async_step_user(self, user_input=None):
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {"detail": ""}
        if user_input:
            self._username = user_input[CONF_USERNAME].strip()
            self._password = user_input[CONF_PASSWORD]

            await self.async_set_unique_id(self._username.lower())
            self._abort_if_unique_id_configured()

            api = NuvolaApi(self.hass, self._username, self._password)
            try:
                await api.login()
                self._students = await api.get_students()
                if not self._students:
                    errors["base"] = "no_students"
                elif len(self._students) == 1:
                    await api.close()
                    return self.async_create_entry(
                        title=f"Nuvola - {self._student_name(self._students[0])}",
                        data={
                            CONF_USERNAME: self._username,
                            CONF_PASSWORD: self._password,
                            CONF_STUDENT_IDS: [int(self._students[0]["id"])],
                        },
                    )
                else:
                    await api.close()
                    return await self.async_step_students()
            except NuvolaInvalidCredentials:
                errors["base"] = "invalid_auth"
            except NuvolaAuthError as err:
                errors["base"] = "login_failed"
                placeholders["detail"] = str(err)
            except NuvolaApiError:
                errors["base"] = "cannot_connect"
            except Exception:
                errors["base"] = "unknown"
            finally:
                await api.close()

        schema = vol.Schema(
            {
                vol.Required(CONF_USERNAME): str,
                vol.Required(CONF_PASSWORD): SECRET_FIELD,
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_students(self, user_input=None):
        errors: dict[str, str] = {}
        options = self._student_options()
        if user_input:
            student_ids = [int(value) for value in user_input[CONF_STUDENT_IDS]]
            if not 1 <= len(student_ids) <= MAX_STUDENTS:
                errors["base"] = "too_many_students"
            else:
                return self.async_create_entry(
                    title=self._entry_title(student_ids),
                    data={
                        CONF_USERNAME: self._username,
                        CONF_PASSWORD: self._password,
                        CONF_STUDENT_IDS: student_ids,
                    },
                )

        return self.async_show_form(
            step_id="students",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STUDENT_IDS): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=options,
                            multiple=True,
                            mode=selector.SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
            errors=errors,
            description_placeholders={"max_students": str(MAX_STUDENTS)},
        )

    async def async_step_reauth(self, entry_data):
        """Nuvola ha rifiutato la password salvata (scaduta o cambiata)."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        entry = self._get_reauth_entry()
        username = entry.data[CONF_USERNAME]
        errors: dict[str, str] = {}
        placeholders = {"username": username, "detail": ""}

        if user_input:
            api = NuvolaApi(self.hass, username, user_input[CONF_PASSWORD])
            try:
                await api.login()
            except NuvolaInvalidCredentials:
                errors["base"] = "invalid_auth"
            except NuvolaAuthError as err:
                errors["base"] = "login_failed"
                placeholders["detail"] = str(err)
            except NuvolaApiError:
                errors["base"] = "cannot_connect"
            except Exception:
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_PASSWORD: user_input[CONF_PASSWORD]}
                )
            finally:
                await api.close()

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): SECRET_FIELD}),
            errors=errors,
            description_placeholders=placeholders,
        )

    def _student_options(self) -> list[dict[str, str]]:
        return [
            {"value": str(student["id"]), "label": self._student_name(student)}
            for student in self._students
        ]

    def _student_name(self, student: dict[str, Any]) -> str:
        return str(
            student.get("nomeCompleto")
            or f"{student.get('nome', '')} {student.get('cognome', '')}".strip()
            or f"Studente {student.get('id', '')}"
        )

    def _entry_title(self, student_ids: list[int]) -> str:
        names = [
            self._student_name(student)
            for student in self._students
            if int(student.get("id", -1)) in student_ids
        ]
        return "Nuvola - " + ", ".join(names)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return NuvolaOptionsFlow()


class NuvolaOptionsFlow(config_entries.OptionsFlow):
    def __init__(self) -> None:
        # config_entry è fornito da Home Assistant: assegnarlo qui dà errore.
        self._students: list[dict[str, Any]] = []

    def _subject_options(self, hidden: list[str]) -> list[str]:
        """Le materie che compaiono nelle lezioni, più quelle già nascoste.

        Ogni scuola chiama a modo suo le voci non didattiche: si sceglie tra quelle viste
        davvero, e si può scrivere un nome a mano.
        """
        names: dict[str, str] = {}
        runtime = getattr(self.config_entry, "runtime_data", None)
        if runtime is not None:
            for coordinator in runtime.coordinators.values():
                for lesson in (coordinator.data or {}).get("lessons", []):
                    if lesson.get("materia"):
                        names.setdefault(str(lesson["materia"]).casefold(), lesson["materia"])
        for name in hidden:
            names.setdefault(name.casefold(), name)
        return sorted(names.values(), key=str.casefold)

    async def async_step_init(self, user_input=None):
        errors: dict[str, str] = {}
        api = NuvolaApi(
            self.hass,
            self.config_entry.data[CONF_USERNAME],
            self.config_entry.data[CONF_PASSWORD],
        )
        try:
            await api.login()
            self._students = await api.get_students()
        except NuvolaAuthError:
            errors["base"] = "invalid_auth"
        except NuvolaApiError:
            errors["base"] = "cannot_connect"
        except Exception:
            errors["base"] = "unknown"
        finally:
            await api.close()

        if errors:
            return self.async_show_form(
                step_id="init",
                data_schema=vol.Schema({}),
                errors=errors,
            )

        if user_input:
            student_ids = [int(value) for value in user_input[CONF_STUDENT_IDS]]
            if not 1 <= len(student_ids) <= MAX_STUDENTS:
                errors["base"] = "too_many_students"
            else:
                documents = min(
                    max(
                        int(user_input.get(CONF_BOARD_DOCUMENTS, DEFAULT_BOARD_DOCUMENTS)),
                        MIN_BOARD_DOCUMENTS,
                    ),
                    MAX_BOARD_DOCUMENTS,
                )
                days = min(
                    max(
                        int(user_input.get(CONF_HOMEWORK_DAYS, DEFAULT_HOMEWORK_DAYS)),
                        MIN_HOMEWORK_DAYS,
                    ),
                    MAX_HOMEWORK_DAYS,
                )
                hidden = [
                    str(name).strip()
                    for name in user_input.get(CONF_HIDDEN_SUBJECTS, [])
                    if str(name).strip()
                ]
                new_options = {
                    **self.config_entry.options,
                    CONF_HIDDEN_SUBJECTS: hidden,
                    CONF_BOARD_DOCUMENTS: documents,
                    CONF_HOMEWORK_DAYS: days,
                }
                self.hass.config_entries.async_update_entry(
                    self.config_entry,
                    data={
                        **self.config_entry.data,
                        CONF_STUDENT_IDS: student_ids,
                    },
                    options=new_options,
                )
                await self.hass.config_entries.async_reload(self.config_entry.entry_id)
                return self.async_create_entry(title="", data=new_options)

        options = [
            {
                "value": str(student["id"]),
                "label": str(
                    student.get("nomeCompleto")
                    or f"{student.get('nome', '')} {student.get('cognome', '')}".strip()
                    or f"Studente {student.get('id', '')}"
                ),
            }
            for student in self._students
        ]
        current = [str(x) for x in self.config_entry.data.get(CONF_STUDENT_IDS, [])]
        hidden = list(self.config_entry.options.get(CONF_HIDDEN_SUBJECTS, []))
        subject_options = self._subject_options(hidden)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STUDENT_IDS, default=current): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=options,
                            multiple=True,
                            mode=selector.SelectSelectorMode.LIST,
                        )
                    ),
                    vol.Optional(
                        CONF_BOARD_DOCUMENTS,
                        default=self.config_entry.options.get(
                            CONF_BOARD_DOCUMENTS, DEFAULT_BOARD_DOCUMENTS
                        ),
                    ): selector.NumberSelector(
                        selector.NumberSelectorConfig(
                            min=MIN_BOARD_DOCUMENTS,
                            max=MAX_BOARD_DOCUMENTS,
                            step=1,
                            mode=selector.NumberSelectorMode.BOX,
                        )
                    ),
                    vol.Optional(CONF_HIDDEN_SUBJECTS, default=hidden): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=subject_options,
                            multiple=True,
                            custom_value=True,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    vol.Optional(
                        CONF_HOMEWORK_DAYS,
                        default=self.config_entry.options.get(
                            CONF_HOMEWORK_DAYS, DEFAULT_HOMEWORK_DAYS
                        ),
                    ): selector.NumberSelector(
                        selector.NumberSelectorConfig(
                            min=MIN_HOMEWORK_DAYS,
                            max=MAX_HOMEWORK_DAYS,
                            step=1,
                            mode=selector.NumberSelectorMode.BOX,
                        )
                    ),
                }
            ),
            errors=errors,
            description_placeholders={"max_students": str(MAX_STUDENTS)},
        )
