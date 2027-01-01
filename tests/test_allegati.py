"""Allegati delle novità: spenti di default; con l'opzione si scaricano solo quelli nuovi."""

from __future__ import annotations

import os
import time
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nuvola.allegati import AttachmentDownloader, safe_id, safe_name
from custom_components.nuvola.api import NuvolaApiError, NuvolaAuthError
from custom_components.nuvola.const import CONF_STUDENT_IDS, DOMAIN

from .conftest import (
    ENTRY_DATA,
    TODAY,
    board_documents,
    documents_page,
    events_for,
    homework_range,
    report_documents_for,
)

ON = {"download_attachments": True}


@pytest.fixture(autouse=True)
def _freeze_today(freezer):
    freezer.move_to(f"{TODAY} 08:00:00")


@pytest.fixture
def media(hass: HomeAssistant, tmp_path: Path) -> Path:
    hass.config.media_dirs = {"local": str(tmp_path)}
    return tmp_path / "nuvola"


@pytest.fixture
def files_api(mock_api):
    mock_api.download = AsyncMock(return_value=(b"%PDF-1.4", "application/pdf"))
    mock_api.get_board_document = AsyncMock(
        return_value={"allegati": [{"id": 900, "nome": "Circolare sciopero.pdf"}]}
    )
    return mock_api


async def _setup(hass: HomeAssistant, options: dict | None = None) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=ENTRY_DATA,
        unique_id="genitore@example.com",
        version=2,
        options=options or {},
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _entity(hass: HomeAssistant, platform: str, unique_id: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(platform, DOMAIN, unique_id)
    assert entity_id
    return entity_id


async def _new_event(hass, entry, freezer, files_api) -> dict:
    """Compare un evento nuovo, copia di quello con l'allegato a-1."""

    def with_new(student_id, endpoint):
        items = events_for(student_id, endpoint)
        if endpoint == "eventi-classe":
            items = [{**items[0], "id": 99, "nome": "Gita"}, *items]
        return items

    files_api.get_events = AsyncMock(side_effect=with_new)
    freezer.tick(timedelta(minutes=30))
    await entry.runtime_data.coordinators[101].async_refresh()
    await hass.async_block_till_done()
    state = hass.states.get(_entity(hass, "event", "101_news"))
    assert state.attributes["event_type"] == "nuovo_evento"
    return dict(state.attributes)


async def test_off_by_default(hass: HomeAssistant, freezer, files_api, media):
    entry = await _setup(hass)
    attributes = await _new_event(hass, entry, freezer, files_api)

    assert "file" not in attributes
    files_api.download.assert_not_called()
    assert not media.exists()


async def test_new_event_attachment_downloaded(hass: HomeAssistant, freezer, files_api, media):
    entry = await _setup(hass, ON)
    attributes = await _new_event(hass, entry, freezer, files_api)

    [path] = attributes["file"]
    assert await hass.async_add_executor_job(Path(path).read_bytes) == b"%PDF-1.4"
    assert Path(path).parent == media / "marco_rossi" / "eventi"
    assert Path(path).name == "99_a-1_circolare.pdf"
    files_api.download.assert_any_await("/alunno/101/eventi-classe/allegato/a-1", 101)
    # il percorso resta sull'evento Novità, non nell'elenco del sensore
    events = hass.states.get(_entity(hass, "sensor", "101_events"))
    assert all("file" not in item for item in events.attributes.get("elenco", []))


async def test_existing_events_not_downloaded(hass: HomeAssistant, files_api, media):
    await _setup(hass, ON)

    # al primo aggiornamento gli eventi che c'erano già non sono novità
    files_api.download.assert_not_called()


async def test_download_error_does_not_break_news(hass: HomeAssistant, freezer, files_api, media):
    files_api.download = AsyncMock(side_effect=NuvolaApiError("giù"))
    entry = await _setup(hass, ON)
    attributes = await _new_event(hass, entry, freezer, files_api)

    assert attributes["file"] == []


async def test_event_endpoints(hass: HomeAssistant, files_api, tmp_path: Path):
    downloader = AttachmentDownloader(hass, files_api, root=tmp_path)
    for origin, endpoint in (
        ("classe", "eventi-classe"),
        ("materia", "eventi-classe-materia"),
        ("alunno", "eventi-alunno"),
    ):
        await downloader.event_files(
            101, "Marco Rossi", {"id": 1, "origine": origin}, [{"id": origin, "nome": "a.pdf"}]
        )
        files_api.download.assert_awaited_with(f"/alunno/101/{endpoint}/allegato/{origin}", 101)


async def test_saved_file_is_reused(hass: HomeAssistant, files_api, tmp_path: Path):
    downloader = AttachmentDownloader(hass, files_api, root=tmp_path)
    event = {"id": 1, "origine": "classe"}
    first = await downloader.event_files(101, "Marco Rossi", event, [{"id": "x", "nome": "a.pdf"}])
    again = await downloader.event_files(101, "Marco Rossi", event, [{"id": "x", "nome": "a.pdf"}])

    assert first == again
    files_api.download.assert_awaited_once()


async def test_ids_cannot_leave_the_folder(hass: HomeAssistant, files_api, tmp_path: Path):
    downloader = AttachmentDownloader(hass, files_api, root=tmp_path / "nuvola")
    [path] = await downloader.event_files(
        101,
        "Marco Rossi",
        {"id": "../../e", "origine": "classe"},
        [{"id": "../../x", "nome": "a.pdf"}],
    )

    assert Path(path).parent == tmp_path / "nuvola" / "marco_rossi" / "eventi"
    assert Path(path).name == "e_x_a.pdf"
    files_api.download.assert_awaited_with("/alunno/101/eventi-classe/allegato/..%2F..%2Fx", 101)


def test_safe_id():
    assert safe_id("../../x") == "x"
    assert safe_id("a/b\\c") == "a_b_c"
    assert safe_id("..") == "x"
    assert safe_id(56) == "56"


async def test_disk_error_skips_only_that_file(
    hass: HomeAssistant, files_api, tmp_path, monkeypatch
):
    from custom_components.nuvola import allegati

    real_write = allegati._write

    def flaky_write(path: Path, content: bytes) -> None:
        if "rotto" in path.name:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.with_name(path.name + ".part").write_bytes(b"mezzo")
            raise OSError("disco pieno")
        real_write(path, content)

    monkeypatch.setattr(allegati, "_write", flaky_write)
    downloader = AttachmentDownloader(hass, files_api, root=tmp_path)
    files = await downloader.event_files(
        101,
        "Marco Rossi",
        {"id": 1, "origine": "classe"},
        [{"id": "a", "nome": "rotto.pdf"}, {"id": "b", "nome": "buono.pdf"}],
    )

    assert [Path(file).name for file in files] == ["1_b_buono.pdf"]


def test_write_removes_partial_file(tmp_path: Path, monkeypatch):
    from custom_components.nuvola import allegati

    target = tmp_path / "a.pdf"
    monkeypatch.setattr(Path, "replace", lambda *_: (_ for _ in ()).throw(OSError("no")))
    with pytest.raises(OSError):
        allegati._write(target, b"x")
    assert list(tmp_path.iterdir()) == []


def _old(path: Path, days: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    stamp = time.time() - days * 86400
    os.utime(path, (stamp, stamp))
    return path


async def test_cleanup_after_keep_days(hass: HomeAssistant, tmp_path: Path):
    root = tmp_path / "nuvola"
    _old(root / "marco_rossi" / "eventi" / "vecchio.pdf", 10)
    _old(root / "marco_rossi" / "eventi" / "recente.pdf", 2)
    downloader = AttachmentDownloader(hass, AsyncMock(), root=root)

    await downloader.async_cleanup()

    assert {file.name for file in root.rglob("*.pdf")} == {"recente.pdf"}


def test_safe_name():
    assert safe_name("Circolare n° 218 – Natale.PDF", None, "x") == "Circolare_n_218_Natale.PDF"
    assert safe_name("", "application/pdf", "allegato") == "allegato.pdf"
    assert safe_name("../../etc/passwd", None, "x") == "etc_passwd.bin"


async def test_options_save_download_choice(hass: HomeAssistant, mock_api):
    entry = MockConfigEntry(
        domain=DOMAIN, data=ENTRY_DATA, unique_id="genitore@example.com", version=2
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_STUDENT_IDS: ["101"],
            "download_attachments": True,
            "download_logged_documents": True,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["download_attachments"] is True
    assert entry.options["download_logged_documents"] is True


async def test_cleanup_continues_when_option_off(hass: HomeAssistant, freezer, files_api, media):
    # nel thread del test, dove vale l'ora finta: 10 giorni prima di oggi
    old = _old(media / "marco_rossi" / "eventi" / "v.pdf", 10)
    entry = await _setup(hass)
    await _new_event(hass, entry, freezer, files_api)

    assert not old.exists()
    files_api.download.assert_not_called()


async def test_expired_copy_is_downloaded_again(hass: HomeAssistant, files_api, tmp_path: Path):
    _old(tmp_path / "marco_rossi" / "eventi" / "1_x_a.pdf", 10)
    downloader = AttachmentDownloader(hass, files_api, root=tmp_path)
    [path] = await downloader.event_files(
        101, "Marco Rossi", {"id": 1, "origine": "classe"}, [{"id": "x", "nome": "a.pdf"}]
    )
    await downloader.async_cleanup()

    files_api.download.assert_awaited_once()
    assert await hass.async_add_executor_job(Path(path).exists)


async def test_auth_error_skips_only_that_file(hass: HomeAssistant, files_api, tmp_path: Path):
    files_api.download = AsyncMock(
        side_effect=[NuvolaAuthError("scaduto"), (b"%PDF", "application/pdf")]
    )
    downloader = AttachmentDownloader(hass, files_api, root=tmp_path)
    files = await downloader.event_files(
        101,
        "Marco Rossi",
        {"id": 1, "origine": "classe"},
        [{"id": "a", "nome": "a.pdf"}, {"id": "b", "nome": "b.pdf"}],
    )

    assert [Path(file).name for file in files] == ["1_b_b.pdf"]


async def _new_document(hass, entry, freezer, files_api, **extra) -> dict:
    """Compare una circolare nuova nella prima bacheca."""
    doc = {**board_documents()[0], "id": 31, "oggetto": "Nuova circolare", **extra}
    files_api.get_board_documents = AsyncMock(
        side_effect=lambda sid, bid, limit, offset=0: documents_page(
            sid, bid, limit, offset, documents=[doc, *board_documents()]
        )
    )
    freezer.tick(timedelta(minutes=30))
    await entry.runtime_data.family.async_refresh()
    await hass.async_block_till_done()
    state = hass.states.get(_entity(hass, "event", f"{entry.entry_id}_family_news"))
    assert state.attributes["event_type"] == "nuovo_documento"
    return dict(state.attributes)


async def test_document_off_by_default(hass: HomeAssistant, freezer, files_api, media):
    entry = await _setup(hass)
    attributes = await _new_document(hass, entry, freezer, files_api)

    assert "file" not in attributes
    files_api.get_board_document.assert_not_called()
    files_api.download.assert_not_called()


async def test_new_document_attachment_downloaded(hass: HomeAssistant, freezer, files_api, media):
    entry = await _setup(hass, ON)
    attributes = await _new_document(hass, entry, freezer, files_api)

    [path] = attributes["file"]
    assert await hass.async_add_executor_job(Path(path).read_bytes) == b"%PDF-1.4"
    assert Path(path).parent == media / "bacheca"
    assert Path(path).name.endswith("Circolare_sciopero.pdf")
    files_api.download.assert_awaited_once_with("/alunno/101/file-preview/900", 101)
    # solo la novità: i documenti che c'erano già non si aprono
    assert files_api.get_board_document.await_count == 1
    # il percorso resta sull'evento Novità, non nell'elenco del sensore
    for state in hass.states.async_all("sensor"):
        assert all("file" not in item for item in state.attributes.get("elenco", []) or [])


async def test_logged_document_still_notified_but_not_opened(
    hass: HomeAssistant, freezer, files_api, media
):
    entry = await _setup(hass, ON)
    attributes = await _new_document(hass, entry, freezer, files_api, logAbilitato=True)

    # la novità arriva lo stesso, senza file: si legge nell'app
    assert attributes["titolo"] == "Nuova circolare"
    assert attributes["registro_letture"] is True
    assert attributes["file"] == []
    files_api.get_board_document.assert_not_called()
    files_api.download.assert_not_called()


async def test_logged_only_in_detail_is_not_downloaded(
    hass: HomeAssistant, freezer, files_api, media
):
    files_api.get_board_document = AsyncMock(
        return_value={"logAbilitato": True, "allegati": [{"id": 900, "nome": "a.pdf"}]}
    )
    entry = await _setup(hass, ON)
    attributes = await _new_document(hass, entry, freezer, files_api)

    assert attributes["file"] == []
    # la notifica dice che il documento registra la lettura
    assert attributes["registro_letture"] is True
    files_api.download.assert_not_called()


async def test_logged_only_in_detail_is_marked_when_chosen(
    hass: HomeAssistant, freezer, files_api, media
):
    files_api.get_board_document = AsyncMock(
        return_value={"logAbilitato": True, "allegati": [{"id": 900, "nome": "a.pdf"}]}
    )
    entry = await _setup(hass, {**ON, "download_logged_documents": True})
    attributes = await _new_document(hass, entry, freezer, files_api)

    assert len(attributes["file"]) == 1
    assert attributes["registro_letture"] is True


async def test_unknown_logging_is_not_opened(hass: HomeAssistant, freezer, files_api, media):
    # l'elenco non dice se il documento registra la lettura: non si apre
    entry = await _setup(hass, ON)
    attributes = await _new_document(hass, entry, freezer, files_api, logAbilitato=None)

    assert attributes["registro_letture"] is None
    assert attributes["file"] == []
    files_api.get_board_document.assert_not_called()


async def test_first_refresh_after_restart_downloads_nothing(hass: HomeAssistant, files_api, media):
    entry = await _setup(hass, ON)
    doc = {**board_documents()[0], "id": 31, "oggetto": "Nuova circolare"}
    files_api.get_board_documents = AsyncMock(
        side_effect=lambda sid, bid, limit, offset=0: documents_page(
            sid, bid, limit, offset, documents=[doc, *board_documents()]
        )
    )
    # la circolare compare mentre l'integrazione riparte: la novità non arriva agli eventi,
    # quindi non si apre e non si scarica niente
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    files_api.get_board_document.assert_not_called()
    files_api.download.assert_not_called()


async def test_boards_missing_at_start_do_not_make_everything_new(
    hass: HomeAssistant, freezer, files_api, media
):
    # al primo aggiornamento Nuvola non dà le bacheche: niente riferimento vuoto, così al giro
    # dopo le circolari che c'erano già non risultano nuove
    boards = files_api.get_boards
    files_api.get_boards = AsyncMock(side_effect=NuvolaApiError("giù"))
    entry = await _setup(hass, ON)
    files_api.get_boards = boards
    freezer.tick(timedelta(minutes=30))
    await entry.runtime_data.family.async_refresh()
    await hass.async_block_till_done()

    assert entry.runtime_data.family.data["news"]["documents"] == []
    files_api.get_board_document.assert_not_called()
    files_api.download.assert_not_called()


async def test_documents_missing_do_not_make_them_new_later(
    hass: HomeAssistant, freezer, files_api, media
):
    # al primo aggiornamento le bacheche ci sono ma i loro documenti no
    documents = files_api.get_board_documents
    files_api.get_board_documents = AsyncMock(side_effect=NuvolaApiError("giù"))
    entry = await _setup(hass, ON)
    files_api.get_board_documents = documents
    freezer.tick(timedelta(minutes=30))
    await entry.runtime_data.family.async_refresh()
    await hass.async_block_till_done()

    assert entry.runtime_data.family.data["news"]["documents"] == []
    files_api.get_board_document.assert_not_called()


async def test_family_refresh_cleans_up(hass: HomeAssistant, freezer, files_api, media):
    # la pulizia parte anche dalla bacheca, non solo dagli aggiornamenti degli alunni
    entry = await _setup(hass, ON)
    # i voti non si leggono più: gli aggiornamenti degli alunni si fermano prima della pulizia
    files_api.get_votes = AsyncMock(side_effect=NuvolaApiError("giù"))
    freezer.tick(timedelta(hours=1))
    old = _old(media / "bacheca" / "v.pdf", 10)
    await _new_document(hass, entry, freezer, files_api)

    assert not old.exists()


async def test_logged_document_downloaded_when_chosen(
    hass: HomeAssistant, freezer, files_api, media
):
    entry = await _setup(hass, {**ON, "download_logged_documents": True})
    attributes = await _new_document(hass, entry, freezer, files_api, logAbilitato=True)

    assert len(attributes["file"]) == 1
    files_api.get_board_document.assert_awaited_once()


async def test_document_detail_error_does_not_break_news(
    hass: HomeAssistant, freezer, files_api, media
):
    files_api.get_board_document = AsyncMock(side_effect=NuvolaApiError("giù"))
    entry = await _setup(hass, ON)
    attributes = await _new_document(hass, entry, freezer, files_api)

    assert attributes["titolo"] == "Nuova circolare"
    assert attributes["file"] == []


async def test_new_report_document_downloaded(hass: HomeAssistant, freezer, files_api, media):
    entry = await _setup(hass, ON)

    def with_new(student_id):
        groups = report_documents_for(student_id)
        if groups:
            groups[0]["documenti"].append({"id": 1600, "nome": "Pagella", "tipo": "pdf"})
        return groups

    files_api.get_report_documents = AsyncMock(side_effect=with_new)
    freezer.tick(timedelta(minutes=30))
    await entry.runtime_data.coordinators[101].async_refresh()
    await hass.async_block_till_done()

    state = hass.states.get(_entity(hass, "event", "101_news"))
    assert state.attributes["event_type"] == "nuovo_documento_scrutinio"
    [path] = state.attributes["file"]
    assert Path(path).parent == media / "marco_rossi" / "scrutinio"
    files_api.download.assert_awaited_once_with("/alunno/101/scrutinio/documento/1600", 101)


async def _new_homework(hass, entry, freezer, files_api, attachments: list) -> dict:
    """Compare un compito nuovo, con gli allegati indicati."""
    day = date.fromisoformat(TODAY)

    def with_new(student_id, start, end):
        items = homework_range(student_id, start, end)
        if student_id == 101 and start <= day <= end:
            new = {
                **homework_range(101, day, day)[0],
                "materia": "Storia",
                "dataAssegnazione": f"{TODAY}T00:00:00+01:00",
                "allegati": attachments,
            }
            items = [new, *items]
        return items

    files_api.get_homework_range = AsyncMock(side_effect=with_new)
    freezer.tick(timedelta(minutes=30))
    await entry.runtime_data.coordinators[101].async_refresh()
    await hass.async_block_till_done()
    state = hass.states.get(_entity(hass, "event", "101_news"))
    assert state.attributes["event_type"] == "nuovo_compito"
    assert state.attributes["materia"] == "Storia"
    return dict(state.attributes)


async def test_new_homework_attachments_downloaded(hass: HomeAssistant, freezer, files_api, media):
    entry = await _setup(hass, ON)
    attributes = await _new_homework(
        hass,
        entry,
        freezer,
        files_api,
        [{"id": "h-1", "nome": "Scheda Romani.pdf"}, {"id": "h-2", "nome": "Mappa.pdf"}],
    )

    folder = media / "marco_rossi" / "compiti"
    assert attributes["file"] == [
        str(folder / f"{TODAY}_h-1_Scheda_Romani.pdf"),
        str(folder / f"{TODAY}_h-2_Mappa.pdf"),
    ]
    assert attributes["allegati"] == 2
    # solo la novità: gli allegati dei compiti che c'erano già non si scaricano
    assert [call.args for call in files_api.download.await_args_list] == [
        ("/alunno/101/compito/allegato/h-1", 101),
        ("/alunno/101/compito/allegato/h-2", 101),
    ]
    # il percorso resta sull'evento Novità, non negli elenchi
    data = entry.runtime_data.coordinators[101].data
    assert all("file" not in item for item in data["homework"])


async def test_homework_off_by_default(hass: HomeAssistant, freezer, files_api, media):
    entry = await _setup(hass)
    attributes = await _new_homework(
        hass, entry, freezer, files_api, [{"id": "h-1", "nome": "Scheda.pdf"}]
    )

    assert "file" not in attributes
    files_api.download.assert_not_called()


async def test_homework_without_attachments(hass: HomeAssistant, freezer, files_api, media):
    entry = await _setup(hass, ON)
    attributes = await _new_homework(hass, entry, freezer, files_api, [])

    assert attributes["file"] == []
    files_api.download.assert_not_called()


async def test_homework_download_error_does_not_break_news(
    hass: HomeAssistant, freezer, files_api, media
):
    files_api.download = AsyncMock(side_effect=NuvolaApiError("giù"))
    entry = await _setup(hass, ON)
    attributes = await _new_homework(
        hass, entry, freezer, files_api, [{"id": "h-1", "nome": "Scheda.pdf"}]
    )

    assert attributes["file"] == []


async def test_custom_report_document_endpoint(hass: HomeAssistant, files_api, tmp_path: Path):
    downloader = AttachmentDownloader(hass, files_api, root=tmp_path)
    await downloader.report_files(101, "Marco Rossi", {"id": 7, "tipo": "pdf-custom"})

    files_api.download.assert_awaited_once_with("/alunno/101/scrutinio/documento-custom/7", 101)
