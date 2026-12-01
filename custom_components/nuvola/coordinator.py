from __future__ import annotations

import contextlib
import logging
import unicodedata
from datetime import date, datetime, timedelta
from statistics import mean
from typing import Any

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import dt as dt_util

from .api import NuvolaApi, NuvolaApiError, NuvolaInvalidCredentials
from .const import COMPITI_DAYS, LESSON_DAYS, UPDATE_INTERVAL_MINUTES

_LOGGER = logging.getLogger(__name__)


def _num(value: Any) -> float | None:
    if value is None:
        return None

    text = str(value).strip().replace(",", ".")
    text = text.replace("½", ".5")

    try:
        return float(text)
    except ValueError:
        return None


def _date(value: Any) -> date | None:
    if not value:
        return None

    text = str(value)[:10]
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue

    return None


def _normalise_name(value: Any) -> str:
    """Normalise a name for comparison, ignoring case, accents and spaces."""
    if not value:
        return ""

    text = unicodedata.normalize("NFKD", str(value)).casefold()
    return "".join(character for character in text if character.isalnum())


def _student_full_name(student: dict[str, Any]) -> str:
    full_name = student.get("nomeCompleto")
    if full_name:
        return _normalise_name(full_name)

    first_name = student.get("nome") or student.get("nomeAlunno") or ""
    last_name = student.get("cognome") or student.get("cognomeAlunno") or ""
    return _normalise_name(f"{first_name} {last_name}")


def _payment_belongs_to_student(
    payment: dict[str, Any],
    student: dict[str, Any],
) -> bool:
    """Return whether a payment explicitly belongs to this student."""
    student_name = _student_full_name(student)
    if not student_name:
        return False

    payment_first_name = payment.get("nomeAlunno") or payment.get("nome")
    payment_last_name = payment.get("cognomeAlunno") or payment.get("cognome")

    if payment_first_name or payment_last_name:
        payment_name = _normalise_name(f"{payment_first_name or ''} {payment_last_name or ''}")
    else:
        payment_name = _normalise_name(
            payment.get("nomeCompleto") or payment.get("alunno") or payment.get("destinatario")
        )

    # Exclude payments without a recognisable student name. Assigning them
    # could mix one student's payments into another student's sensor.
    return bool(payment_name and payment_name == student_name)


def _text(value: Any) -> str:
    """Testo di un campo che può essere stringa o lista di stringhe."""
    if value is None:
        return ""
    if isinstance(value, list):
        return "\n".join(str(part).strip() for part in value if str(part).strip())
    return str(value).strip()


def homework_entry(item: dict[str, Any], day: date) -> dict[str, Any]:
    """Compito nel formato esposto dalle entità."""
    assigned = _date(item.get("dataAssegnazione"))
    attachments = item.get("allegati")
    return {
        "data": day.isoformat(),
        "materia": item.get("materia") or item.get("nomeMateria"),
        "descrizione": _text(item.get("descrizioneCompito") or item.get("descrizione")),
        "docente": item.get("docente"),
        "assegnato_il": assigned.isoformat() if assigned else None,
        "allegati": len(attachments) if isinstance(attachments, list) else 0,
    }


def lesson_entries(blocks: list[dict[str, Any]], day: date) -> list[dict[str, Any]]:
    """Argomenti di una giornata: Nuvola li raggruppa per ora di lezione."""
    entries: list[dict[str, Any]] = []
    for block in blocks:
        for hour in block.get("ore") or []:
            if not isinstance(hour, dict):
                continue
            for topic in hour.get("argomenti") or []:
                if not isinstance(topic, dict):
                    continue
                attachments = topic.get("allegati")
                videos = topic.get("video_youtube")
                entries.append(
                    {
                        "data": day.isoformat(),
                        "ora": hour.get("numeroOra"),
                        "dalle": hour.get("inizioOra"),
                        "alle": hour.get("fineOra"),
                        "materia": topic.get("materia"),
                        "docente": topic.get("docente"),
                        "tipo": topic.get("tipo"),
                        "argomento": _text(topic.get("nomeArgomento")),
                        "descrizione": _text(topic.get("descrizioneEstesa")),
                        "note": _text(topic.get("annotazioni")),
                        "allegati": len(attachments) if isinstance(attachments, list) else 0,
                        "video": len(videos) if isinstance(videos, list) else 0,
                    }
                )
    return entries


def vote_entry(vote: dict[str, Any]) -> dict[str, Any]:
    """Voto nel formato esposto dalle entità."""
    return {
        "data": vote.get("data"),
        "materia": vote.get("nomeMateria") or vote.get("materia"),
        "valutazione": vote.get("valutazione", vote.get("valore")),
        "tipo": vote.get("tipologia") or vote.get("tipo"),
        "docente": vote.get("docente"),
        "descrizione": vote.get("descrizione"),
    }


def _vote_number(vote: dict[str, Any]) -> float | None:
    """Valore numerico di un voto che fa media, altrimenti None.

    Alla primaria i voti sono giudizi ("Intermedio", "Avanzato"...) con
    faMedia false: non entrano nella media.
    """
    if vote.get("faMedia") is False:
        return None
    for key in ("valutazioneMatematica", "valore", "valutazione"):
        number = _num(vote.get(key))
        if number is not None and 0 < number <= 10:
            return number
    return None


def student_name(student: dict[str, Any]) -> str:
    return str(
        student.get("nomeCompleto")
        or f"{student.get('nome', '')} {student.get('cognome', '')}".strip()
        or f"Studente {student.get('id', '')}"
    )


class NuvolaCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass, api: NuvolaApi, student_id: int) -> None:
        self.api = api
        self.student_id = student_id

        super().__init__(
            hass,
            _LOGGER,
            name=f"Nuvola studente {student_id}",
            update_interval=timedelta(minutes=UPDATE_INTERVAL_MINUTES),
        )

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            students = await self.api.get_students()
            student = next(
                (item for item in students if int(item.get("id", -1)) == self.student_id),
                None,
            )
            if not student:
                raise UpdateFailed("Studente non trovato nell'account Nuvola.")

            periods = await self.api.get_periods(self.student_id)
            current_period = next(
                (item for item in periods if item.get("corrente") is True),
                periods[-1] if periods else None,
            )

            votes = await self.api.get_votes(self.student_id)
            absences = await self.api.get_absences(self.student_id)
            notes = await self.api.get_notes(self.student_id)
            notifications = await self.api.get_notification_count(self.student_id)

            subjects: list[dict[str, Any]] = []
            if current_period and current_period.get("id") is not None:
                try:
                    subjects = await self.api.get_subject_votes(
                        self.student_id,
                        int(current_period["id"]),
                    )
                except NuvolaApiError as err:
                    _LOGGER.warning(
                        "Medie per materia non disponibili: %s",
                        err,
                    )

            homework: list[dict[str, Any]] = []
            today = dt_util.now().date()

            for offset in range(COMPITI_DAYS):
                day = today + timedelta(days=offset)
                try:
                    items = await self.api.get_homework(
                        self.student_id,
                        day.strftime("%d-%m-%Y"),
                    )
                except NuvolaApiError as err:
                    _LOGGER.warning(
                        "Compiti non disponibili per %s: %s",
                        day,
                        err,
                    )
                    continue

                homework.extend(homework_entry(item, day) for item in items)

            # Argomenti delle lezioni: oggi e i giorni precedenti, dal più recente.
            # Alcune scuole non li compilano: un errore non è un problema.
            lessons: list[dict[str, Any]] = []
            for offset in range(LESSON_DAYS):
                day = today - timedelta(days=offset)
                if day.weekday() == 6:  # domenica
                    continue
                try:
                    blocks = await self.api.get_lessons(self.student_id, day.strftime("%d-%m-%Y"))
                except NuvolaApiError as err:
                    _LOGGER.debug("Argomenti non disponibili per %s: %s", day, err)
                    continue
                lessons.extend(lesson_entries(blocks, day))

            events: list[dict[str, Any]] = []
            for endpoint in (
                "eventi-classe",
                "eventi-classe-materia",
                "eventi-alunno",
            ):
                # Non tutte le scuole espongono tutti i tipi di evento.
                with contextlib.suppress(NuvolaApiError):
                    events.extend(await self.api.get_events(self.student_id, endpoint))

            payments: list[dict[str, Any]] = []
            try:
                all_payments = await self.api.get_payments(self.student_id)
                payments = [
                    payment
                    for payment in all_payments
                    if _payment_belongs_to_student(payment, student)
                ]
            except NuvolaApiError:
                pass

            visible_votes = [vote for vote in votes if vote.get("visibile", True) is not False]

            numeric_votes = [
                number for number in (_vote_number(vote) for vote in visible_votes) if number
            ]

            averages = []
            for subject in subjects:
                number = _num(subject.get("media"))
                if number is not None and 0 < number <= 10:
                    averages.append(number)

            # Nuvola restituisce i voti dal più recente: a parità di data vale
            # l'ordine dell'API (il sort è stabile).
            dated_votes = [
                (vote_date, vote)
                for vote in visible_votes
                if (vote_date := _date(vote.get("data"))) is not None
            ]
            dated_votes.sort(key=lambda item: item[0], reverse=True)
            last_vote = vote_entry(dated_votes[0][1]) if dated_votes else None
            last_day = dated_votes[0][0] if dated_votes else None
            last_day_votes = [vote_entry(vote) for day, vote in dated_votes if day == last_day]
            # La media esiste solo se almeno un voto fa media: alla primaria i voti
            # sono giudizi, e senza voti non si sa ancora che tipo di scuola sia.
            averaging = any(_vote_number(vote) is not None for vote in visible_votes)

            absence_count = sum(
                1 for item in absences if str(item.get("tipo", "")).lower() == "assenza"
            )
            late_count = sum(
                1 for item in absences if str(item.get("tipo", "")).lower() == "ritardo"
            )
            exit_count = sum(
                1 for item in absences if str(item.get("tipo", "")).lower() == "uscita"
            )
            unjustified_count = sum(1 for item in absences if item.get("giustificata") is False)

            return {
                "student": student,
                "periods": periods,
                "current_period": current_period,
                "votes": visible_votes,
                "subjects": subjects,
                "absences": absences,
                "notes": notes,
                "notifications": notifications,
                "homework": homework,
                "lessons": lessons,
                "events": events,
                "payments": payments,
                "stats": {
                    "average_votes": (round(mean(numeric_votes), 2) if numeric_votes else None),
                    "average_subjects": (round(mean(averages), 2) if averages else None),
                    "absence_count": absence_count,
                    "late_count": late_count,
                    "exit_count": exit_count,
                    "unjustified_count": unjustified_count,
                },
                "last_vote": last_vote,
                "last_day_votes": last_day_votes,
                "has_average": averaging,
                "last_update": dt_util.utcnow(),
            }

        except NuvolaInvalidCredentials as err:
            # Password scaduta o cambiata: Home Assistant chiede di reinserirla
            # e smette di ritentare, così l'account non rischia blocchi.
            raise ConfigEntryAuthFailed(str(err)) from err
        except NuvolaApiError as err:
            raise UpdateFailed(str(err)) from err
        except Exception as err:
            _LOGGER.exception("Errore inatteso aggiornando Nuvola")
            raise UpdateFailed(f"Errore inatteso: {err}") from err
