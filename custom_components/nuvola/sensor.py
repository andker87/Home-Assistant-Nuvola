from __future__ import annotations

import re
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

from .entity import NuvolaEntity

# Attributi grandi: visibili nell'interfaccia ma non salvati nella cronologia.
_UNRECORDED = frozenset({"elenco", "materie", "da_pagare", "voti_ultimo_giorno", "compiti"})


def today_iso() -> str:
    """Oggi secondo il fuso orario di Home Assistant."""
    return dt_util.now().date().isoformat()


# --- Lezioni -------------------------------------------------------------------


def _lessons_today_list(data):
    today = today_iso()
    return [x for x in data.get("lessons", []) if x["data"] == today]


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
    }


# --- Compiti -------------------------------------------------------------------


def _homework_today_list(data):
    today = today_iso()
    return [x for x in data.get("homework", []) if x["data"] == today]


# --- Pagamenti ---------------------------------------------------------------

# Stati che NON sono "da pagare". Qualsiasi altro stato (es. "DA PAGARE",
# "NON PAGATO", "SCADUTO", "IN ATTESA") viene considerato ancora dovuto.
_NOT_DUE_STATES = {"PAGATO", "ANNULLATO", "RIMBORSATO", "ELIMINATO"}


def _is_due(payment: dict[str, Any]) -> bool:
    state = str(payment.get("statoPagamento") or "").strip().upper()
    return state not in _NOT_DUE_STATES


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


def _compact_payment(payment: dict[str, Any]) -> dict[str, Any]:
    # Solo i campi utili: gli attributi molto grandi non vengono salvati
    # nella cronologia di Home Assistant (limite 16 KB).
    return {
        "tassa": payment.get("tassa"),
        "rata": payment.get("rata"),
        "scadenza": payment.get("dataScadenzaRata"),
        "importo": payment.get("importo"),
        "importo_euro": _amount(payment),
        "stato": payment.get("statoPagamento"),
        "data_pagamento": payment.get("dataPagamento"),
        "pagabile_online": payment.get("pagabileOnline"),
    }


def _payments_due(data) -> int:
    return sum(1 for x in data.get("payments", []) if _is_due(x))


def _payments_attrs(data):
    payments = data.get("payments", [])
    due = [x for x in payments if _is_due(x)]
    amounts = [a for a in (_amount(x) for x in due) if a is not None]
    deadlines = [x.get("dataScadenzaRata") for x in due if x.get("dataScadenzaRata")]
    return {
        "totale_pagamenti": len(payments),
        "totale_da_pagare": round(sum(amounts), 2),
        "prossima_scadenza": min(deadlines) if deadlines else None,
        "da_pagare": [_compact_payment(x) for x in due],
        "elenco": [_compact_payment(x) for x in payments],
    }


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
    ),
    NuvolaSensorDescription(
        key="notes_count",
        name="Note",
        icon="mdi:alert",
        value_fn=lambda d: len(d.get("notes", [])),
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
        key="homework_next_days",
        name="Compiti prossimi giorni",
        icon="mdi:book-clock",
        value_fn=lambda d: len(d.get("homework", [])),
        attrs_fn=lambda d: {"elenco": d.get("homework", [])},
    ),
    NuvolaSensorDescription(
        key="lessons_today",
        name="Lezioni di oggi",
        icon="mdi:notebook-outline",
        value_fn=lambda d: len(_lessons_today_list(d)),
        attrs_fn=lambda d: {"elenco": _lessons_today_list(d)},
    ),
    NuvolaSensorDescription(
        key="lessons_recent",
        name="Lezioni recenti",
        icon="mdi:notebook-multiple",
        value_fn=lambda d: len(d.get("lessons", [])),
        attrs_fn=lambda d: {"elenco": d.get("lessons", [])},
    ),
    NuvolaSensorDescription(
        key="events",
        name="Eventi",
        icon="mdi:calendar-star",
        value_fn=lambda d: len(d.get("events", [])),
        attrs_fn=lambda d: {"elenco": d.get("events", [])},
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


async def async_setup_entry(hass, entry, async_add_entities):
    for coordinator in entry.runtime_data.coordinators.values():
        async_add_entities(
            NuvolaSensor(coordinator, description)
            for description in SENSORS
            if description.exists_fn(coordinator.data)
        )
        _add_later(entry, coordinator, async_add_entities)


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
