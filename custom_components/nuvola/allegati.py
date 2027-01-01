"""Allegati delle novità, scaricati solo se l'utente lo sceglie nelle opzioni (spento di default).

Quando compare una novità (evento, compito, documento di bacheca o di scrutinio) i suoi file si
scaricano e l'evento "Novità" riceve l'attributo `file` con i percorsi, così un'automazione li può
allegare a una notifica o a una mail. Nulla di ciò che c'era già prima.

I documenti di bacheca che in Nuvola registrano la lettura (`logAbilitato`) si scaricano solo con
un'opzione a parte: aprirli potrebbe risultare come letti nell'app.

I file restano nella cartella media di Home Assistant, in `nuvola/`, e si cancellano dopo
ATTACHMENT_KEEP_DAYS giorni, anche dopo aver spento l'opzione.
"""

from __future__ import annotations

import logging
import mimetypes
import os
import re
import time
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import quote

from homeassistant.core import HomeAssistant
from homeassistant.util import slugify

from .api import NuvolaApi, NuvolaApiError, NuvolaAuthError
from .const import ATTACHMENT_KEEP_DAYS, ATTACHMENTS_FOLDER

_LOGGER = logging.getLogger(__name__)

CLEANUP_EVERY = 3600  # secondi tra due pulizie della cartella
EVENT_ENDPOINTS = {
    "classe": "eventi-classe",
    "materia": "eventi-classe-materia",
    "alunno": "eventi-alunno",
}
BOARD_FOLDER = "bacheca"
REPORTS_FOLDER = "scrutinio"


def safe_name(name: Any, mime: str | None, fallback: str) -> str:
    """Nome di file solo ASCII (alcune mail lo mettono nell'intestazione), estensione tenuta."""
    text = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode()
    text = re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("._") or fallback
    stem, dot, ext = text.rpartition(".")
    if not dot or not stem:
        stem = text
        ext = (mimetypes.guess_extension((mime or "").split(";")[0].strip()) or ".bin")[1:]
    return f"{stem[:100]}.{ext[:8]}"


def safe_id(value: Any) -> str:
    """Identificativo di Nuvola dentro un nome di file: niente `/`, `..` o altri caratteri."""
    return re.sub(r"[^A-Za-z0-9-]+", "_", str(value)).strip("_")[:40] or "x"


def _inside(root: Path, path: Path) -> bool:
    """Il percorso resta dentro la cartella (controllo sul testo, senza toccare il disco)."""
    return Path(os.path.normpath(path)).is_relative_to(os.path.normpath(root))


def _write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    try:
        partial.write_bytes(content)
        partial.replace(path)
    except OSError:
        partial.unlink(missing_ok=True)
        raise


def _existing(folder: Path, prefix: str, oldest: float) -> Path | None:
    """Copia già scaricata e non ancora scaduta (una scaduta sparirebbe alla prossima pulizia)."""
    if folder.is_dir():
        for file in folder.iterdir():
            if (
                file.name.startswith(prefix)
                and not file.name.endswith(".part")
                and file.stat().st_mtime >= oldest
            ):
                return file
    return None


class AttachmentDownloader:
    """Scarica gli allegati delle novità e tiene in ordine la cartella."""

    def __init__(
        self,
        hass: HomeAssistant,
        api: NuvolaApi,
        *,
        enabled: bool = True,
        include_logged: bool = False,
        keep_days: int = ATTACHMENT_KEEP_DAYS,
        root: Path | None = None,
    ) -> None:
        self.hass = hass
        self.api = api
        # Spento: nessun nuovo download, ma i file già scaricati si cancellano lo stesso.
        self.enabled = enabled
        self.include_logged = include_logged
        self.keep_days = keep_days
        media = hass.config.media_dirs.get("local") or hass.config.path("media")
        self.root = root or Path(media) / ATTACHMENTS_FOLDER
        self._last_cleanup = 0.0

    async def _save(
        self, folder: Path, prefix: str, name: Any, path: str, student_id: int
    ) -> str | None:
        """Un file: già presente si riusa, altrimenti si scarica.

        Un errore (di rete o del disco) vale solo per quel file: gli altri vanno avanti.
        """
        try:
            oldest = time.time() - self.keep_days * 86400
            existing = await self.hass.async_add_executor_job(_existing, folder, prefix, oldest)
        except OSError as err:
            _LOGGER.warning("Cartella degli allegati non leggibile: %s", err)
            return None
        if existing is not None:
            return str(existing)
        try:
            content, mime = await self.api.download(path, student_id)
        except (NuvolaApiError, NuvolaAuthError) as err:
            _LOGGER.warning("Allegato non scaricato: %s", err)
            return None
        target = folder / f"{prefix}{safe_name(name, mime, 'allegato')}"
        if not _inside(self.root, target):
            _LOGGER.warning("Allegato ignorato: percorso fuori dalla cartella")
            return None
        try:
            await self.hass.async_add_executor_job(_write, target, content)
        except OSError as err:
            _LOGGER.warning("Allegato non salvato: %s", err)
            return None
        return str(target)

    async def _save_all(
        self, folder: Path, prefix: str, base: str, attachments: list[Any], student_id: int
    ) -> list[str]:
        """Un elenco di allegati: `base` è l'indirizzo della richiesta, senza l'id del file."""
        files: list[str] = []
        for item in attachments:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            saved = await self._save(
                folder,
                f"{prefix}_{safe_id(item['id'])}_",
                item.get("nome"),
                f"{base}/{quote(str(item['id']), safe='')}",
                student_id,
            )
            if saved:
                files.append(saved)
        return files

    async def event_files(
        self, student_id: int, student: str, event: dict[str, Any], attachments: list[Any]
    ) -> list[str]:
        """Allegati di un evento (classe, materia o alunno)."""
        endpoint = EVENT_ENDPOINTS.get(str(event.get("origine")), "eventi-classe")
        return await self._save_all(
            self.root / (slugify(student) or str(student_id)) / "eventi",
            safe_id(event.get("id") or "evento"),
            f"/alunno/{student_id}/{endpoint}/allegato",
            attachments,
            student_id,
        )

    async def homework_files(
        self, student_id: int, student: str, homework: dict[str, Any], attachments: list[Any]
    ) -> list[str]:
        """Allegati di un compito (schede, esercizi). I compiti non hanno un id: nel nome del
        file c'è la data di consegna."""
        return await self._save_all(
            self.root / (slugify(student) or str(student_id)) / "compiti",
            safe_id(homework.get("data") or "compito"),
            f"/alunno/{student_id}/compito/allegato",
            attachments,
            student_id,
        )

    async def report_files(self, student_id: int, student: str, doc: dict[str, Any]) -> list[str]:
        """Documento di scrutinio (pagella, scheda...): un file solo."""
        if not doc.get("id"):
            return []
        kind = "documento-custom" if "custom" in str(doc.get("tipo") or "") else "documento"
        folder = self.root / (slugify(student) or str(student_id)) / REPORTS_FOLDER
        saved = await self._save(
            folder,
            f"{safe_id(doc['id'])}_",
            f"{doc.get('titolo') or doc['id']}.pdf",
            f"/alunno/{student_id}/scrutinio/{kind}/{quote(str(doc['id']), safe='')}",
            student_id,
        )
        return [saved] if saved else []

    async def document_files(self, student_id: int, doc: dict[str, Any]) -> list[str]:
        """Allegati di un documento di bacheca (circolare).

        Gli allegati sono solo nel dettaglio. Se il documento registra la lettura, o l'elenco non
        lo dice (`registro_letture` vero o None), non si apre nemmeno il dettaglio, a meno che
        l'utente l'abbia scelto. Se lo dice solo il dettaglio, `registro_letture` diventa vero
        anche in `doc`, la copia che va sull'evento.
        """
        if doc.get("id") is None or doc.get("bacheca_id") is None:
            return []
        if doc.get("registro_letture") is not False and not self.include_logged:
            return []
        try:
            detail = await self.api.get_board_document(student_id, doc["bacheca_id"], doc["id"])
        except (NuvolaApiError, NuvolaAuthError) as err:
            _LOGGER.warning("Dettaglio del documento non letto: %s", err)
            return []
        if detail.get("logAbilitato"):
            doc["registro_letture"] = True
            if not self.include_logged:
                return []
        return await self._save_all(
            self.root / BOARD_FOLDER,
            f"{safe_id(doc['bacheca_id'])}_{safe_id(doc['id'])}",
            f"/alunno/{student_id}/file-preview",
            detail.get("allegati") or [],
            student_id,
        )

    async def async_cleanup(self, force: bool = False) -> None:
        """Toglie i file più vecchi di keep_days giorni, al massimo una volta l'ora."""
        now = time.time()
        if not force and now - self._last_cleanup < CLEANUP_EVERY:
            return
        self._last_cleanup = now
        await self.hass.async_add_executor_job(self._cleanup, now - self.keep_days * 86400)

    def _cleanup(self, before: float) -> None:
        if not self.root.is_dir():
            return
        for file in self.root.rglob("*"):
            try:
                if file.is_file() and file.stat().st_mtime < before:
                    file.unlink()
            except OSError as err:
                _LOGGER.debug("File non rimosso: %s", err)
