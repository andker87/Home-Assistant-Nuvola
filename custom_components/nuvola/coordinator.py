from __future__ import annotations

import contextlib
import logging
import unicodedata
from datetime import date, datetime, timedelta
from statistics import mean
from typing import TYPE_CHECKING, Any

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import dt as dt_util

from .api import NuvolaApi, NuvolaApiError, NuvolaAuthError, NuvolaInvalidCredentials
from .const import (
    BOARD_FETCH_CAP,
    BOARD_PAGE_SIZE,
    DEFAULT_HOMEWORK_DAYS,
    LESSON_DAYS,
    MAX_RANGE_DAYS,
    UPDATE_INTERVAL_MINUTES,
)
from .novita import NewsTracker

if TYPE_CHECKING:
    from .allegati import AttachmentDownloader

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


def date_chunks(start: date, end: date, size: int = MAX_RANGE_DAYS):
    """Intervalli di al massimo `size` giorni: Nuvola rifiuta quelli più lunghi."""
    while start <= end:
        stop = min(start + timedelta(days=size - 1), end)
        yield start, stop
        start = stop + timedelta(days=1)


def lesson_entries(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Argomenti: Nuvola li raggruppa per ora di lezione, con il giorno in ogni ora."""
    entries: list[dict[str, Any]] = []
    for block in blocks:
        for hour in block.get("ore") or []:
            day = _date(hour.get("giorno")) if isinstance(hour, dict) else None
            if day is None:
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


def subject_entry(item: dict[str, Any]) -> dict[str, Any]:
    """Materia con i suoi voti (giudizi o numeri), dal più recente."""
    votes = [
        {
            "data": _iso(vote.get("data")),
            "valutazione": vote.get("valutazione"),
            # Numero solo se il voto è numerico (medie e superiori); None per i giudizi.
            "numero": _num(vote.get("valutazione")),
        }
        for vote in item.get("voti") or []
        if isinstance(vote, dict)
    ]
    return {
        "materia": item.get("materia") or item.get("nomeMateria"),
        "media": _num(item.get("media")),
        "voti": votes,
        "numero_voti": len(votes),
    }


def _lesson_key(entry: dict[str, Any]) -> tuple:
    return (
        entry["data"],
        entry["materia"],
        entry["argomento"],
        entry["descrizione"],
        entry["docente"],
        entry["tipo"],
    )


def summarize_lessons(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Unisce le ore consecutive con la stessa materia e lo stesso argomento."""
    groups: list[dict[str, Any]] = []
    for entry in entries:
        last = groups[-1] if groups else None
        hour = entry["ora"]
        if (
            last is not None
            and hour is not None
            and last["last"] is not None
            and last["key"] == _lesson_key(entry)
            and hour in (last["last"], last["last"] + 1)
        ):
            if hour != last["last"]:
                last["last"] = hour
                last["entry"]["alle"] = entry["alle"]
            continue
        groups.append(
            {"key": _lesson_key(entry), "first": hour, "last": hour, "entry": dict(entry)}
        )

    summary = []
    for group in groups:
        first, last = group["first"], group["last"]
        item = group["entry"]
        item.pop("ora")
        item["ore"] = (
            None if first is None else f"{first}ª" if first == last else f"{first}ª-{last}ª"
        )
        summary.append(item)
    return summary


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


_EVENT_DROP = {"coloreSfondo", "coloreTesto", "coloreBordo", "idNotifica"}


def event_entry(item: dict[str, Any], origin: str) -> dict[str, Any]:
    """Evento senza i campi grafici; `origine` dice da quale elenco arriva."""
    entry = {key: value for key, value in item.items() if key not in _EVENT_DROP}
    attachments = item.get("allegati")
    entry["allegati"] = (
        [str(a.get("nome") or "") for a in attachments if isinstance(a, dict)]
        if isinstance(attachments, list)
        else []
    )
    entry["origine"] = origin
    return entry


def absence_entry(item: dict[str, Any]) -> dict[str, Any]:
    """Assenza, ritardo o uscita; da giustificare se non lo è ancora e si può."""
    day = _date(item.get("data"))
    justified = bool(item.get("giustificata"))
    justifiable = item.get("giustificabile") is not False
    return {
        "tipo": str(item.get("tipo") or "").strip().capitalize(),
        "data": day.isoformat() if day else None,
        "giustificata": justified,
        "giustificabile": justifiable,
        "da_giustificare": (not justified) and justifiable,
    }


def _iso(value: Any) -> str | None:
    day = _date(value)
    return day.isoformat() if day else None


def document_entry(item: dict[str, Any], board_name: Any, board_id: int) -> dict[str, Any]:
    """Documento di bacheca; `letto` è None se Nuvola non lo dice."""
    meta = item.get("metadata")
    return {
        "id": item.get("id"),
        "bacheca_id": board_id,
        "bacheca": board_name,
        "titolo": _text(item.get("oggetto")),
        "categoria": item.get("nomeVoceTitolario"),
        "numero": item.get("numeroRegistro"),
        "data_numero": _iso(item.get("dataNumeroRegistro")),
        "pubblicato_il": _iso(item.get("dataPubblicazione")),
        "archiviato_il": _iso(item.get("dataArchiviazione")),
        "letto": meta.get("isRead") if isinstance(meta, dict) else None,
        "adesione_richiesta": bool(item.get("adesioneRichiesta")),
        "scadenza_adesione": _iso(item.get("dataScadenzaAdesione")),
        # Aprire il documento potrebbe risultare come letto nell'app. None: Nuvola non lo dice.
        "registro_letture": (
            None if item.get("logAbilitato") is None else bool(item["logAbilitato"])
        ),
    }


def note_entry(item: dict[str, Any]) -> dict[str, Any]:
    """Nota di un docente: disciplinare, di merito o altro, come la chiama la scuola."""
    return {
        "id": item.get("id"),
        "data": _iso(item.get("data")),
        "tipologia": _text(item.get("tipologia")),
        "materia": _text(item.get("materia")),
        "docente": _text(item.get("docente")),
        "descrizione": _text(item.get("descrizione")),
        "letta": item.get("letta"),
    }


def report_document_entries(groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Documenti di scrutinio in un elenco unico, nell'ordine di Nuvola; `gruppo` dice dove sono."""
    return [
        {
            "id": doc.get("id"),
            "titolo": _text(doc.get("nome")),
            "gruppo": _text(group.get("nome")),
            "tipo": doc.get("tipo"),
            "spiegazione": _text(doc.get("spiegazione")),
        }
        for group in groups
        for doc in group.get("documenti") or []
        if isinstance(doc, dict)
    ]


def _note_key(note: dict[str, Any]) -> str:
    return str(note.get("id") or f"{note['data']}|{note['materia']}|{note['docente']}")


def _report_document_key(doc: dict[str, Any]) -> str:
    return str(doc.get("id") or f"{doc['gruppo']}|{doc['titolo']}")


def _vote_key(vote: dict[str, Any]) -> str:
    """Impronta di un voto: Nuvola non dà un identificativo.

    La descrizione non c'è di proposito: se il docente la corregge non è un voto nuovo.
    Due voti uguali nello stesso giorno restano distinti perché si contano.
    """
    parts = (
        _iso(vote.get("data")),
        vote.get("nomeMateria") or vote.get("materia"),
        vote.get("valutazione", vote.get("valore")),
        vote.get("tipologia") or vote.get("tipo"),
    )
    return "|".join(str(part or "") for part in parts)


def _homework_key(entry: dict[str, Any]) -> str:
    """Data di consegna, materia e assegnazione: una modifica del testo non è una novità."""
    return f"{entry['data']}|{entry['materia']}|{entry['assegnato_il']}"


def _event_key(event: dict[str, Any]) -> str:
    return str(event.get("id") or f"{event.get('nome')}|{event.get('dataInizio')}")


def student_name(student: dict[str, Any]) -> str:
    return str(
        student.get("nomeCompleto")
        or f"{student.get('nome', '')} {student.get('cognome', '')}".strip()
        or f"Studente {student.get('id', '')}"
    )


class NuvolaCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(
        self,
        hass,
        api: NuvolaApi,
        student_id: int,
        homework_days: int = DEFAULT_HOMEWORK_DAYS,
        tracker: NewsTracker | None = None,
        hidden_subjects: list[str] | None = None,
        downloader: AttachmentDownloader | None = None,
    ) -> None:
        self.api = api
        self.student_id = student_id
        self.homework_days = homework_days
        self.hidden_subjects = {_normalise_name(name) for name in hidden_subjects or []} - {""}
        self.tracker = tracker
        self.downloader = downloader

        super().__init__(
            hass,
            _LOGGER,
            name=f"Nuvola studente {student_id}",
            update_interval=timedelta(minutes=UPDATE_INTERVAL_MINUTES),
        )

    def _detect_news(
        self,
        votes: list[dict[str, Any]],
        homework: list[dict[str, Any]],
        events: list[dict[str, Any]],
        today: date,
        notes: list[dict[str, Any]] | None = None,
        report_documents: list[dict[str, Any]] | None = None,
    ) -> dict[str, list[dict[str, Any]]]:
        """Voti, compiti, eventi, note e documenti di scrutinio comparsi dall'ultimo giro."""
        news: dict[str, list[dict[str, Any]]] = {
            "votes": [],
            "homework": [],
            "events": [],
            "notes": [],
            "report_documents": [],
        }
        tracker = self.tracker
        if tracker is None:
            return news
        scope = f"s{self.student_id}"
        news["votes"] = [
            vote_entry(votes[i]) for i in tracker.new(scope, "votes", [_vote_key(v) for v in votes])
        ]
        # Con un orizzonte diverso cambiano i compiti visibili: nuovo riferimento, nessuna novità.
        news["homework"] = [
            homework[i]
            for i in tracker.new(
                scope,
                f"homework{self.homework_days}",
                [_homework_key(h) for h in homework],
                prune_before=(today - timedelta(days=60)).isoformat(),
            )
        ]
        news["events"] = [
            events[i] for i in tracker.new(scope, "events", [_event_key(e) for e in events])
        ]
        # Tipi nuovi per chi aggiorna: il primo confronto fa solo da riferimento, niente raffica.
        notes = notes or []
        news["notes"] = [
            notes[i] for i in tracker.new(scope, "notes", [_note_key(n) for n in notes])
        ]
        # Se Nuvola non ha risposto (None) non si confronta: un elenco vuoto per errore come
        # primo riferimento farebbe sembrare nuovi tutti i documenti quando ricompaiono.
        if report_documents is not None:
            news["report_documents"] = [
                report_documents[i]
                for i in tracker.new(
                    scope,
                    "report_documents",
                    [_report_document_key(d) for d in report_documents],
                )
            ]
        return news

    async def _download_news(
        self,
        news: dict[str, list[dict[str, Any]]],
        attachments: dict[str, list[Any]],
        homework_attachments: dict[str, list[Any]],
        name: str,
    ) -> None:
        """Allegati delle novità appena comparse (compiti, eventi e documenti di scrutinio):
        l'evento Novità riceve `file` con i percorsi.

        Copie, non gli stessi elementi degli elenchi: `file` resta solo sull'evento Novità. Un
        problema con un file non ferma l'aggiornamento. Al primo aggiornamento dopo l'avvio le
        novità non arrivano agli eventi, quindi non si scarica niente.
        """
        downloader = self.downloader
        assert downloader is not None
        try:
            if downloader.enabled and self.data is not None:
                news["homework"] = [
                    {
                        **item,
                        "file": await downloader.homework_files(
                            self.student_id,
                            name,
                            item,
                            homework_attachments.get(_homework_key(item), []),
                        ),
                    }
                    for item in news["homework"]
                ]
                news["events"] = [
                    {
                        **event,
                        "file": await downloader.event_files(
                            self.student_id, name, event, attachments.get(_event_key(event), [])
                        ),
                    }
                    for event in news["events"]
                ]
                news["report_documents"] = [
                    {**doc, "file": await downloader.report_files(self.student_id, name, doc)}
                    for doc in news["report_documents"]
                ]
            await downloader.async_cleanup()
        except Exception:
            _LOGGER.exception("Allegati delle novità non scaricati")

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

            # Non tutte le scuole pubblicano i documenti di scrutinio: se Nuvola non risponde
            # restano quelli dell'aggiornamento precedente, senza segnalare novità.
            report_documents: list[dict[str, Any]] | None = None
            try:
                report_documents = report_document_entries(
                    await self.api.get_report_documents(self.student_id)
                )
            except NuvolaApiError as err:
                _LOGGER.debug("Documenti di scrutinio non disponibili: %s", err)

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
            # Allegati dei compiti con il loro identificativo, solo per scaricarli: negli attributi
            # resta il numero. Due compiti con la stessa chiave li mettono insieme.
            homework_attachments: dict[str, list[Any]] = {}
            today = dt_util.now().date()

            # Una richiesta ogni 16 giorni invece di una per giorno.
            for start, end in date_chunks(today, today + timedelta(days=self.homework_days - 1)):
                try:
                    items = await self.api.get_homework_range(self.student_id, start, end)
                except NuvolaApiError as err:
                    _LOGGER.warning("Compiti non disponibili dal %s al %s: %s", start, end, err)
                    continue
                for item in items:
                    day = _date(item.get("dataConsegna"))
                    if day is not None:
                        entry = homework_entry(item, day)
                        homework.append(entry)
                        if isinstance(item.get("allegati"), list):
                            homework_attachments.setdefault(_homework_key(entry), []).extend(
                                item["allegati"]
                            )
            # Nuvola li restituisce senza ordinarli per data.
            homework.sort(key=lambda entry: entry["data"])

            # Argomenti delle lezioni: oggi e i giorni precedenti, dal più recente.
            # Alcune scuole non li compilano: un errore non è un problema.
            lessons: list[dict[str, Any]] = []
            try:
                blocks = await self.api.get_lessons_range(
                    self.student_id, today - timedelta(days=LESSON_DAYS - 1), today
                )
            except NuvolaApiError as err:
                _LOGGER.debug("Argomenti non disponibili: %s", err)
            else:
                lessons = [
                    entry
                    for entry in lesson_entries(blocks)
                    if _normalise_name(entry["materia"]) not in self.hidden_subjects
                ]
                # Giorni dal più recente, ore in ordine.
                lessons.sort(key=lambda entry: entry["ora"] or 0)
                lessons.sort(key=lambda entry: entry["data"], reverse=True)

            events: list[dict[str, Any]] = []
            # Allegati con il loro identificativo, solo per scaricarli: negli attributi restano
            # i nomi.
            attachments: dict[str, list[Any]] = {}
            for endpoint, origin in (
                ("eventi-classe", "classe"),
                ("eventi-classe-materia", "materia"),
                ("eventi-alunno", "alunno"),
            ):
                # Non tutte le scuole espongono tutti i tipi di evento.
                with contextlib.suppress(NuvolaApiError):
                    found = await self.api.get_events(self.student_id, endpoint)
                    for item in found:
                        entry = event_entry(item, origin)
                        events.append(entry)
                        if isinstance(item.get("allegati"), list):
                            attachments[_event_key(entry)] = item["allegati"]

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
            absence_list = sorted(
                (absence_entry(item) for item in absences),
                key=lambda item: item["data"] or "",
                reverse=True,
            )
            unjustified = [item for item in absence_list if not item["giustificata"]]
            to_justify = [item for item in unjustified if item["giustificabile"]]
            unjustified_count = len(unjustified)
            recent_votes = [vote_entry(vote) for vote in visible_votes[:10]]

            # Dalla più recente; a parità di data vale l'ordine di Nuvola (il sort è stabile).
            note_list = sorted(
                (note_entry(item) for item in notes),
                key=lambda item: item["data"] or "",
                reverse=True,
            )

            news = self._detect_news(
                visible_votes, homework, events, today, note_list, report_documents
            )
            if report_documents is None:
                report_documents = (self.data or {}).get("report_documents", [])
            if self.tracker is not None:
                await self.tracker.async_save()
            if self.downloader is not None:
                await self._download_news(
                    news, attachments, homework_attachments, student_name(student)
                )

            return {
                "student": student,
                "periods": periods,
                "current_period": current_period,
                "votes": visible_votes,
                "subjects": subjects,
                "subject_list": [subject_entry(item) for item in subjects],
                "period_name": (current_period or {}).get("nome"),
                "absences": absences,
                "absence_list": absence_list,
                "unjustified_list": unjustified,
                "to_justify": to_justify,
                "recent_votes": recent_votes,
                "notes": notes,
                "note_list": note_list,
                "report_documents": report_documents,
                "notifications": notifications,
                "homework": homework,
                "lessons": lessons,
                "lessons_summary": summarize_lessons(lessons),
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
                "news": news,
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


class NuvolaFamilyCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Dati dell'account uguali per tutti i figli: le bacheche della scuola."""

    def __init__(
        self,
        hass,
        api: NuvolaApi,
        student_ids: list[int],
        documents: int,
        tracker: NewsTracker | None = None,
        downloader: AttachmentDownloader | None = None,
    ) -> None:
        self.api = api
        self.student_ids = student_ids
        self.documents = documents
        self.tracker = tracker
        self.downloader = downloader

        super().__init__(
            hass,
            _LOGGER,
            name="Nuvola famiglia",
            update_interval=timedelta(minutes=UPDATE_INTERVAL_MINUTES),
        )

    async def _download_news(
        self, new_documents: list[dict[str, Any]], boards: dict[int, dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Allegati dei documenti appena comparsi, letti con l'alunno della loro bacheca.

        Copie, non gli stessi elementi dell'elenco: `file` resta solo sull'evento Novità.
        """
        downloader = self.downloader
        assert downloader is not None
        result: list[dict[str, Any]] = []
        for doc in new_documents:
            item = dict(doc)
            board = boards.get(doc.get("bacheca_id"))
            try:
                item["file"] = (
                    await downloader.document_files(board["student"], item) if board else []
                )
            except Exception:
                _LOGGER.exception("Allegati del documento non scaricati")
                item["file"] = []
            result.append(item)
        return result

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            # Le bacheche si scoprono: l'identificativo cambia da scuola a scuola.
            boards: dict[int, dict[str, Any]] = {}
            # Le novità si cercano solo se si è letto tutto: un elenco a metà farebbe sembrare
            # nuovi, al giro dopo, i documenti che mancavano.
            complete = True
            for student_id in self.student_ids:
                try:
                    found = await self.api.get_boards(student_id)
                except NuvolaApiError as err:
                    _LOGGER.debug("Bacheche non disponibili: %s", err)
                    complete = False
                    continue
                for board in found:
                    if board.get("id") is not None:
                        boards.setdefault(
                            int(board["id"]), {"nome": board.get("nome"), "student": student_id}
                        )

            # Si leggono tutti i documenti (200 per richiesta): i non letti e le adesioni
            # si contano su tutti, `documents` decide solo quanti se ne mostrano.
            documents: list[dict[str, Any]] = []
            total = 0
            for board_id, board in boards.items():
                fetched = 0
                board_total: int | None = None
                while fetched < BOARD_FETCH_CAP:
                    try:
                        items, board_total = await self.api.get_board_documents(
                            board["student"], board_id, BOARD_PAGE_SIZE, fetched
                        )
                    except NuvolaApiError as err:
                        _LOGGER.debug("Documenti della bacheca non disponibili: %s", err)
                        complete = False
                        break
                    documents.extend(
                        document_entry(item, board["nome"], board_id) for item in items
                    )
                    fetched += len(items)
                    if (
                        not items
                        or len(items) < BOARD_PAGE_SIZE
                        or (board_total is not None and fetched >= board_total)
                    ):
                        break
                total += board_total if board_total is not None else fetched

            documents.sort(
                key=lambda doc: (doc["pubblicato_il"] or "", doc["id"] or 0), reverse=True
            )
            new_documents: list[dict[str, Any]] = []
            if self.tracker is not None and boards and complete:
                keys = [f"{doc['bacheca_id']}:{doc['id']}" for doc in documents]
                new_documents = [
                    documents[i] for i in self.tracker.new("family", "documents", keys)
                ]
                await self.tracker.async_save()
            if self.data is None:
                # Al primo aggiornamento dopo l'avvio le novità non arrivano agli eventi:
                # restano viste, senza aprire né scaricare niente.
                new_documents = []
            if self.downloader is not None:
                if self.downloader.enabled and new_documents:
                    new_documents = await self._download_news(new_documents, boards)
                # La pulizia anche da qui: non dipende dagli aggiornamenti degli alunni.
                try:
                    await self.downloader.async_cleanup()
                except Exception:
                    _LOGGER.exception("Pulizia degli allegati non riuscita")

            return {
                "boards": [board["nome"] for board in boards.values() if board["nome"]],
                "news": {"documents": new_documents},
                "documents": documents[: self.documents],
                "all_documents": documents,
                "total": total,
                "last_update": dt_util.utcnow(),
            }
        except NuvolaInvalidCredentials as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except (NuvolaAuthError, NuvolaApiError) as err:
            raise UpdateFailed(str(err)) from err
