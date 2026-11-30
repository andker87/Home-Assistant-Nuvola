from __future__ import annotations

from datetime import date, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .entity import NuvolaEntity


def _description(item: dict) -> str:
    parts = [item.get("descrizione") or ""]
    if item.get("docente"):
        parts.append(f"Docente: {item['docente']}")
    if item.get("assegnato_il"):
        assigned = date.fromisoformat(item["assegnato_il"])
        parts.append(f"Assegnato il {assigned:%d/%m/%Y}")
    if item.get("allegati"):
        parts.append(f"Allegati: {item['allegati']} (vedi Nuvola)")
    return "\n\n".join(part for part in parts if part)


class NuvolaCalendar(NuvolaEntity, CalendarEntity):
    """Un evento di tutto il giorno per ogni compito, nel giorno di consegna."""

    _attr_name = "Scadenze e compiti"
    _attr_icon = "mdi:calendar-school"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "calendar")

    def _build_events(self) -> list[CalendarEvent]:
        events = [
            CalendarEvent(
                summary=f"Compiti: {item.get('materia') or 'materia non indicata'}",
                start=(day := date.fromisoformat(item["data"])),
                end=day + timedelta(days=1),
                description=_description(item),
            )
            for item in self.coordinator.data.get("homework", [])
        ]
        events.sort(key=lambda event: (event.start, event.summary))
        return events

    @property
    def event(self) -> CalendarEvent | None:
        """Il prossimo compito (o quello di oggi)."""
        today = dt_util.now().date()
        return next((e for e in self._build_events() if e.end > today), None)

    async def async_get_events(
        self,
        hass: HomeAssistant,
        start_date: datetime,
        end_date: datetime,
    ) -> list[CalendarEvent]:
        start = dt_util.as_local(start_date).date()
        end = dt_util.as_local(end_date)
        # La fine dell'intervallo è esclusiva.
        last = end.date() if end.time() > datetime.min.time() else end.date() - timedelta(days=1)
        return [e for e in self._build_events() if e.end > start and e.start <= last]


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities) -> None:
    async_add_entities(
        NuvolaCalendar(coordinator) for coordinator in entry.runtime_data.coordinators.values()
    )
