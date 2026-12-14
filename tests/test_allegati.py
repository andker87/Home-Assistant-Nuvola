"""Allegati degli eventi: spenti di default; con l'opzione si scaricano quelli dei nuovi eventi."""

from __future__ import annotations

import os
import time
from datetime import timedelta
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nuvola.allegati import AttachmentDownloader, safe_name
from custom_components.nuvola.api import NuvolaApiError
from custom_components.nuvola.const import CONF_STUDENT_IDS, DOMAIN

from .conftest import ENTRY_DATA, TODAY, events_for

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
        result["flow_id"], {CONF_STUDENT_IDS: ["101"], "download_attachments": True}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["download_attachments"] is True
