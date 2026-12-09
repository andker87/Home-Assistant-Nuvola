from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from .coordinator import _date
from .entity import NuvolaEntity, NuvolaFamilyEntity

# Attributi grandi: visibili nell'interfaccia ma non salvati nella cronologia.
_UNRECORDED = frozenset(
    {"elenco", "materie", "da_pagare", "voti_ultimo_giorno", "ultimi_voti", "compiti", "bacheche"}
)


def today_iso() -> str:
    """Oggi secondo il fuso orario di Home Assistant."""
    return dt_util.now().date().isoformat()


# --- Compiti: prossima consegna --------------------------------------------------


def _next_due(data):
    """Compiti della prima data dopo oggi in cui c'è qualcosa da consegnare."""
    today = dt_util.now().date()
    upcoming = [x for x in data.get("homework", []) if x["data"] > today.isoformat()]
    if not upcoming:
        return {"data": None, "giorni_mancanti": None, "elenco": []}
    day = min(x["data"] for x in upcoming)
    return {
        "data": day,
        "giorni_mancanti": (_date(day) - today).days,
        "elenco": [x for x in upcoming if x["data"] == day],
    }


# --- Lezioni -------------------------------------------------------------------


def _lessons_today_list(data):
    today = today_iso()
    return [x for x in data.get("lessons", []) if x["data"] == today]


def _lessons_today_summary(data):
    today = today_iso()
    return [x for x in data.get("lessons_summary", []) if x["data"] == today]


# --- Voti ----------------------------------------------------------------------


def _average(data):
    stats = data["stats"]
    if stats.get("average_subjects") is not None:
        return stats["average_subjects"]
    return stats.get("average_votes")


def _subject_attrs(data):
    return {
        "materie": [
            {
                "materia": x.get("materia") or x.get("nomeMateria"),
                "media": x.get("media"),
                "voti": x.get("voti", []),
            }
            for x in data.get("subjects", [])
        ]
    }


def _last_vote(data):
    vote = data.get("last_vote")
    return vote.get("valutazione") if vote else None


def _last_vote_attrs(data):
    vote = data.get("last_vote") or {}
    return {
        "data": vote.get("data"),
        "materia": vote.get("materia"),
        "docente": vote.get("docente"),
        "descrizione": vote.get("descrizione"),
        "tipo": vote.get("tipo"),
        "voti_ultimo_giorno": data.get("last_day_votes", []),
        "ultimi_voti": data.get("recent_votes", []),
    }


# --- Compiti -------------------------------------------------------------------


def _homework_today_list(data):
    today = today_iso()
    return [x for x in data.get("homework", []) if x["data"] == today]


def _homework_assigned_today(data):
    today = today_iso()
    return [x for x in data.get("homework", []) if x.get("assegnato_il") == today]


# --- Pagamenti ---------------------------------------------------------------

# Stati che NON sono "da pagare": pagato, annullato, rimborso, tutti gli "esente".
# Qualsiasi altro stato (es. "DA PAGARE", "NON PAGATO", "SCADUTO") è ancora dovuto.
_NOT_DUE_STATES = {"PAGATO", "ANNULLATO", "RIMBORSO", "RIMBORSATO", "ELIMINATO"}


def _state(payment: dict[str, Any]) -> str:
    return str(payment.get("statoPagamento") or "").strip().upper()


def _is_due(payment: dict[str, Any]) -> bool:
    state = _state(payment)
    return not (state in _NOT_DUE_STATES or state.startswith("ESENTE"))


def _amount(payment: dict[str, Any]) -> float | None:
    """Parse amounts like '8,00 €' or '1.250,50 €'."""
    raw = re.sub(r"[^\d,.]", "", str(payment.get("importo") or ""))
    if not raw:
        return None
    if "," in raw:
        raw = raw.replace(".", "").replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


def _clean_title(value: Any) -> str:
    """Toglie la ripetizione 'Titolo (Titolo)' che Nuvola mette in alcune descrizioni."""
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    match = re.fullmatch(r"(.+?) ?\((.+)\)", text)
    if match and match.group(1).strip().casefold() == match.group(2).strip().casefold():
        return match.group(1).strip()
    return text


def _compact_payment(payment: dict[str, Any], today) -> dict[str, Any]:
    # Solo i campi utili: gli attributi molto grandi non vengono salvati
    # nella cronologia di Home Assistant (limite 16 KB).
    deadline = _date(payment.get("dataScadenzaRata"))
    return {
        "tassa": _clean_title(payment.get("tassa")),
        "rata": payment.get("rata"),
        "scadenza": deadline.isoformat() if deadline else payment.get("dataScadenzaRata"),
        "scaduto": bool(deadline and deadline < today and _is_due(payment)),
        "importo": payment.get("importo"),
        "importo_euro": _amount(payment),
        "stato": payment.get("statoPagamento"),
        "data_pagamento": payment.get("dataPagamento"),
        "pagabile_online": payment.get("pagabileOnline"),
    }


def _payments_due(data) -> int:
    return sum(1 for x in data.get("payments", []) if _is_due(x))


def _payments_attrs(data):
    today = dt_util.now().date()
    payments = data.get("payments", [])
    due = [x for x in payments if _is_due(x)]
    overdue = [
        x for x in due if (day := _date(x.get("dataScadenzaRata"))) is not None and day < today
    ]
    deadlines = sorted(day for x in due if (day := _date(x.get("dataScadenzaRata"))) is not None)

    def total(items):
        return round(sum(a for a in (_amount(x) for x in items) if a is not None), 2)

    return {
        "totale_pagamenti": len(payments),
        "totale_da_pagare": total(due),
        "scaduti": len(overdue),
        "totale_scaduto": total(overdue),
        "prossima_scadenza": deadlines[0].isoformat() if deadlines else None,
        "giorni_alla_scadenza": (deadlines[0] - today).days if deadlines else None,
        "per_stato": dict(Counter(_state(x) or "SCONOSCIUTO" for x in payments)),
        "da_pagare": [_compact_payment(x, today) for x in due],
        "elenco": [_compact_payment(x, today) for x in payments],
    }


# --- Eventi ----------------------------------------------------------------------


def _events_unread(data):
    return [x for x in data.get("events", []) if x.get("visto") is False]


def _event_adhesions(data):
    """Eventi che chiedono un'adesione non ancora data e non scaduta."""
    today = today_iso()
    due = []
    for event in data.get("events", []):
        if not event.get("adesioneRichiesta") or event.get("adesioneEspressa"):
            continue
        deadline = _date(event.get("scadenzaAdesione"))
        if deadline is not None and deadline.isoformat() < today:
            continue
        due.append(event)
    return due


# --- Bacheche (dispositivo Famiglia) ----------------------------------------------


def _doc_active(doc) -> bool:
    archived = doc.get("archiviato_il")
    return not (archived and archived <= today_iso())


def _docs_unread(data):
    return [d for d in data.get("all_documents", []) if d["letto"] is False and _doc_active(d)]


def _docs_adhesions(data):
    """Documenti con adesione richiesta e scadenza non passata (Nuvola non dice se già data)."""
    today = today_iso()
    return [
        d
        for d in data.get("all_documents", [])
        if d["adesione_richiesta"]
        and d["scadenza_adesione"]
        and d["scadenza_adesione"] >= today
        and _doc_active(d)
    ]


# --- Entità --------------------------------------------------------------------


@dataclass(frozen=True, kw_only=True)
class NuvolaSensorDescription(SensorEntityDescription):
    value_fn: Callable[[dict[str, Any]], Any]
    attrs_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None
    exists_fn: Callable[[dict[str, Any]], bool] = lambda data: True


SENSORS: tuple[NuvolaSensorDescription, ...] = (
    NuvolaSensorDescription(
        key="average",
        name="Media",
        icon="mdi:school",
        value_fn=_average,
        attrs_fn=_subject_attrs,
        # Solo con almeno un voto che fa media (non alla primaria, dove i voti
        # sono giudizi). Se arriva più tardi, il sensore viene creato allora.
        exists_fn=lambda data: data.get("has_average", False),
    ),
    NuvolaSensorDescription(
        key="last_vote",
        name="Ultimo voto",
        icon="mdi:clipboard-text",
        value_fn=_last_vote,
        attrs_fn=_last_vote_attrs,
    ),
    NuvolaSensorDescription(
        key="subject_votes",
        name="Voti per materia",
        icon="mdi:format-list-bulleted-square",
        # Materie con almeno un voto; l'elenco ha tutte le materie, anche senza voti.
        value_fn=lambda d: sum(1 for x in d.get("subject_list", []) if x["voti"]),
        attrs_fn=lambda d: {
            "periodo": d.get("period_name"),
            "elenco": d.get("subject_list", []),
        },
        exists_fn=lambda d: bool(d.get("subject_list")),
    ),
    NuvolaSensorDescription(
        key="vote_count",
        name="Numero voti",
        icon="mdi:format-list-numbered",
        value_fn=lambda d: len(d.get("votes", [])),
    ),
    NuvolaSensorDescription(
        key="absence_count",
        name="Assenze",
        icon="mdi:calendar-remove",
        value_fn=lambda d: d["stats"]["absence_count"],
        attrs_fn=lambda d: {"elenco": d.get("absence_list", [])},
    ),
    NuvolaSensorDescription(
        key="late_count",
        name="Ritardi",
        icon="mdi:clock-alert-outline",
        value_fn=lambda d: d["stats"]["late_count"],
    ),
    NuvolaSensorDescription(
        key="exit_count",
        name="Uscite anticipate",
        icon="mdi:exit-run",
        value_fn=lambda d: d["stats"]["exit_count"],
    ),
    NuvolaSensorDescription(
        key="unjustified_count",
        name="Assenze non giustificate",
        icon="mdi:alert-circle-outline",
        value_fn=lambda d: d["stats"]["unjustified_count"],
        attrs_fn=lambda d: {
            "elenco": d.get("unjustified_list", []),
            "da_giustificare": len(d.get("to_justify", [])),
        },
    ),
    NuvolaSensorDescription(
        key="notes_count",
        name="Note",
        icon="mdi:alert",
        value_fn=lambda d: len(d.get("notes", [])),
        # Dalla più recente: data, tipologia, materia, docente, descrizione.
        attrs_fn=lambda d: {"elenco": d.get("note_list", [])},
    ),
    NuvolaSensorDescription(
        key="report_documents",
        name="Documenti di scrutinio",
        icon="mdi:file-certificate",
        value_fn=lambda d: len(d.get("report_documents", [])),
        attrs_fn=lambda d: {"elenco": d.get("report_documents", [])},
    ),
    NuvolaSensorDescription(
        key="notifications",
        name="Notifiche non lette",
        icon="mdi:bell",
        value_fn=lambda d: d.get("notifications", 0),
    ),
    NuvolaSensorDescription(
        key="homework_today",
        name="Compiti oggi",
        icon="mdi:book-open-page-variant",
        value_fn=lambda d: len(_homework_today_list(d)),
        attrs_fn=lambda d: {"elenco": _homework_today_list(d)},
    ),
    NuvolaSensorDescription(
        key="homework_assigned_today",
        name="Compiti assegnati oggi",
        icon="mdi:book-plus",
        value_fn=lambda d: len(_homework_assigned_today(d)),
        attrs_fn=lambda d: {"elenco": _homework_assigned_today(d)},
    ),
    NuvolaSensorDescription(
        key="homework_next_days",
        name="Compiti prossimi giorni",
        icon="mdi:book-clock",
        value_fn=lambda d: len(d.get("homework", [])),
        attrs_fn=lambda d: {"elenco": d.get("homework", [])},
    ),
    NuvolaSensorDescription(
        key="homework_next_due",
        name="Prossima consegna",
        icon="mdi:calendar-arrow-right",
        value_fn=lambda d: len(_next_due(d)["elenco"]),
        attrs_fn=_next_due,
    ),
    NuvolaSensorDescription(
        key="lessons_today",
        name="Lezioni di oggi",
        icon="mdi:notebook-outline",
        value_fn=lambda d: len(_lessons_today_list(d)),
        attrs_fn=lambda d: {
            "riepilogo": _lessons_today_summary(d),
            "elenco": _lessons_today_list(d),
        },
    ),
    NuvolaSensorDescription(
        key="lessons_recent",
        name="Lezioni recenti",
        icon="mdi:notebook-multiple",
        value_fn=lambda d: len(d.get("lessons", [])),
        attrs_fn=lambda d: {
            "riepilogo": d.get("lessons_summary", []),
            "elenco": d.get("lessons", []),
        },
    ),
    NuvolaSensorDescription(
        key="events",
        name="Eventi",
        icon="mdi:calendar-star",
        value_fn=lambda d: len(d.get("events", [])),
        attrs_fn=lambda d: {"elenco": d.get("events", [])},
    ),
    NuvolaSensorDescription(
        key="events_unread",
        name="Eventi non letti",
        icon="mdi:calendar-alert",
        value_fn=lambda d: len(_events_unread(d)),
        attrs_fn=lambda d: {"elenco": _events_unread(d)},
    ),
    NuvolaSensorDescription(
        key="event_adhesions",
        name="Adesioni da dare",
        icon="mdi:clipboard-check-outline",
        value_fn=lambda d: len(_event_adhesions(d)),
        attrs_fn=lambda d: {"elenco": _event_adhesions(d)},
    ),
    NuvolaSensorDescription(
        key="payments",
        name="Pagamenti da pagare",
        icon="mdi:cash-clock",
        value_fn=_payments_due,
        attrs_fn=_payments_attrs,
    ),
    NuvolaSensorDescription(
        key="last_update",
        name="Ultimo aggiornamento",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("last_update"),
    ),
)


FAMILY_SENSORS: tuple[NuvolaSensorDescription, ...] = (
    NuvolaSensorDescription(
        key="board_unread",
        name="Bacheca: documenti non letti",
        icon="mdi:email-alert-outline",
        value_fn=lambda d: len(_docs_unread(d)),
        attrs_fn=lambda d: {"elenco": _docs_unread(d)},
    ),
    NuvolaSensorDescription(
        key="board_adhesions",
        name="Bacheca: adesioni in scadenza",
        icon="mdi:clipboard-clock-outline",
        value_fn=lambda d: len(_docs_adhesions(d)),
        attrs_fn=lambda d: {"elenco": _docs_adhesions(d)},
    ),
    NuvolaSensorDescription(
        key="board_documents",
        name="Bacheca: documenti",
        icon="mdi:bulletin-board",
        value_fn=lambda d: d["total"],
        attrs_fn=lambda d: {"bacheche": d["boards"], "elenco": d["documents"]},
    ),
)


class NuvolaSensor(NuvolaEntity, SensorEntity):
    entity_description: NuvolaSensorDescription
    _unrecorded_attributes = _UNRECORDED

    def __init__(self, coordinator, description: NuvolaSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self):
        if self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.coordinator.data)


class NuvolaFamilySensor(NuvolaFamilyEntity, SensorEntity):
    entity_description: NuvolaSensorDescription
    _unrecorded_attributes = _UNRECORDED

    def __init__(self, coordinator, entry_id: str, description: NuvolaSensorDescription) -> None:
        super().__init__(coordinator, entry_id, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self):
        if self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.coordinator.data)


async def async_setup_entry(hass, entry, async_add_entities):
    for coordinator in entry.runtime_data.coordinators.values():
        async_add_entities(
            NuvolaSensor(coordinator, description)
            for description in SENSORS
            if description.exists_fn(coordinator.data)
        )
        _add_later(entry, coordinator, async_add_entities)

    family = entry.runtime_data.family
    if family is not None:
        _add_family(entry, family, async_add_entities)


def _add_family(entry, family, async_add_entities) -> None:
    """I sensori della bacheca esistono solo se la scuola ha almeno una bacheca."""
    added = False

    @callback
    def _check() -> None:
        nonlocal added
        if added or not family.data or not family.data.get("boards"):
            return
        added = True
        async_add_entities(
            NuvolaFamilySensor(family, entry.entry_id, description)
            for description in FAMILY_SENSORS
        )

    _check()
    entry.async_on_unload(family.async_add_listener(_check))


def _add_later(entry, coordinator, async_add_entities) -> None:
    """Crea i sensori che non avevano ancora senso al primo avvio.

    Esempio: la "Media" compare al primo voto numerico, senza riavviare e
    senza lasciare entità orfane per chi ha solo giudizi.
    """
    pending = [d for d in SENSORS if not d.exists_fn(coordinator.data)]
    if not pending:
        return

    @callback
    def _check() -> None:
        ready = [d for d in pending if coordinator.data and d.exists_fn(coordinator.data)]
        if not ready:
            return
        for description in ready:
            pending.remove(description)
        async_add_entities(NuvolaSensor(coordinator, d) for d in ready)

    entry.async_on_unload(coordinator.async_add_listener(_check))
