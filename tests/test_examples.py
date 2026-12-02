"""Gli esempi di card e automazioni funzionano davvero sul motore di Home Assistant."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
import yaml
from homeassistant.core import HomeAssistant
from homeassistant.helpers.template import Template
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nuvola.const import DOMAIN

from .conftest import ENTRY_DATA, TODAY

EXAMPLES = Path(__file__).parent.parent / "examples"
NAMES = {"NOME1": "marco_rossi", "NOME2": "giulia_rossi", "NOME": "marco_rossi"}


@pytest.fixture(autouse=True)
def _freeze_today(freezer):
    freezer.move_to(f"{TODAY} 08:00:00")


def _load(path: Path):
    text = path.read_text()
    for placeholder, name in NAMES.items():
        text = text.replace(placeholder, name)
    return yaml.safe_load(text)


def _strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from _strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from _strings(value)


def _render(hass: HomeAssistant, text: str, **variables) -> str:
    return Template(text, hass).async_render(variables=variables, parse_result=False).strip()


async def _setup(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, data=ENTRY_DATA, unique_id="genitore@example.com", version=2
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _card(name: str):
    return _load(EXAMPLES / "lovelace" / f"{name}.yaml")


@pytest.mark.parametrize(
    "path", sorted((EXAMPLES / "lovelace").glob("*.yaml")), ids=lambda p: p.stem
)
async def test_every_template_renders_and_every_entity_exists(hass: HomeAssistant, mock_api, path):
    await _setup(hass)
    card = _load(path)

    for text in _strings(card):
        if "{{" in text or "{%" in text:
            output = _render(hass, text)
            assert "None" not in output and "Error" not in output, f"{path.name}: {output!r}"
        elif text.startswith("sensor.nuvola_"):
            assert hass.states.get(text) is not None, f"{path.name}: {text} non esiste"


async def test_homework_card(hass: HomeAssistant, mock_api):
    await _setup(hass)
    output = _render(hass, _card("compiti")["content"])

    assert "### Per oggi" in output
    assert "- **Matematica**: Pag. 12 es. 1-5 Ripassare le tabelline" in output
    assert "- **Italiano**: Leggere il cap. 3" in output
    assert "### Prossima consegna: domani" in output
    assert "- **Inglese**: Imparare i colori" in output


async def test_homework_card_names_the_weekday_when_not_tomorrow(
    hass: HomeAssistant, mock_api, freezer
):
    """Il venerdì sera la prossima consegna è lunedì, non "domani"."""
    freezer.move_to("2026-12-04 18:00:00")
    monday = {
        "materia": "Storia",
        "descrizioneCompito": ["Studiare i Romani"],
        "docente": "Gialli",
        "dataAssegnazione": "2026-12-04T00:00:00+01:00",
        "dataConsegna": "2026-12-07T00:00:00+01:00",
        "allegati": [],
    }
    mock_api.get_homework_range.side_effect = lambda s, start, end: (
        [monday] if start <= date(2026, 12, 7) <= end else []
    )
    await _setup(hass)
    output = _render(hass, _card("compiti")["content"])

    assert "### Prossima consegna: lunedì 07/12" in output
    assert "- **Storia**: Studiare i Romani" in output


async def test_family_homework_card(hass: HomeAssistant, mock_api):
    await _setup(hass)
    output = _render(hass, _card("compiti-famiglia")["content"])

    assert "## Primo figlio" in output and "## Secondo figlio" in output
    assert "- Inglese: Imparare i colori" in output
    assert "- Storia: Ripassare i Romani" in output
    assert "**Per domani**" in output


async def test_lessons_card_hides_canteen_and_merges_hours(hass: HomeAssistant, mock_api):
    await _setup(hass)
    output = _render(hass, _card("lezioni")["content"])

    assert "Matematica: Equazioni di primo grado" in output
    assert "08:15-09:15" in output
    assert "ªª" not in output
    assert "Mensa" not in output


async def test_grades_card_is_a_table_without_empty_subjects(hass: HomeAssistant, mock_api):
    await _setup(hass)
    output = _render(hass, _card("voti")["content"])

    assert "_1° Quadrimestre_" in output
    assert "| Materia | Voti |" in output
    assert "| Matematica | 8 (20/11), 7½ (05/11) |" in output
    assert "Servizio Mensa" not in output


async def test_payments_card_marks_overdue(hass: HomeAssistant, mock_api):
    await _setup(hass)
    output = _render(hass, _card("pagamenti")["content"])

    assert "Da pagare: 10.00 €" in output
    assert "🟡" in output  # senza scadenza non risulta scaduto


async def test_board_card(hass: HomeAssistant, mock_api):
    await _setup(hass)
    output = _render(hass, _card("bacheca")["content"])

    assert "**Non letti: 2**" in output
    assert "- Sciopero del 4 dicembre _(30/11)_" in output
    assert "**Adesioni in scadenza: 1**" in output
    assert "- Uscita didattica (entro 10/12)" in output


async def test_mushroom_card_templates(hass: HomeAssistant, mock_api):
    await _setup(hass)
    cards = _card("mushroom")["cards"]

    assert _render(hass, cards[0]["secondary"]) == "2 da consegnare"
    assert _render(hass, cards[0]["icon_color"]) == "orange"
    assert _render(hass, cards[1]["primary"]) == "Domani"
    assert _render(hass, cards[1]["secondary"]) == "Inglese"
    assert _render(hass, cards[1]["icon_color"]) == "red"
    chips = cards[2]["chips"]
    assert _render(hass, chips[0]["content"]) == "0 assegnati oggi"
    assert _render(hass, chips[1]["content"]) == "Italiano: 7½"


async def test_mushroom_family_card(hass: HomeAssistant, mock_api):
    await _setup(hass)
    cards = _card("mushroom-famiglia")["cards"]

    assert _render(hass, cards[1]["primary"]) == "Marco Rossi"
    assert _render(hass, cards[1]["secondary"]) == "Domani: Inglese"
    assert _render(hass, cards[2]["primary"]) == "Giulia Rossi"
    assert _render(hass, cards[2]["secondary"]) == "Domani: Storia"
    assert _render(hass, cards[3]["secondary"]) == "2 da leggere · 1 adesioni in scadenza"


async def test_assigned_today_card(hass: HomeAssistant, mock_api):
    await _setup(hass)
    content = _card("compiti-assegnati-oggi")["content"]
    assert "Oggi nessun compito nuovo" in _render(hass, content)

    mock_api.get_homework_range.side_effect = None
    mock_api.get_homework_range.return_value = [
        {
            "materia": "Musica",
            "descrizioneCompito": ["Ripassare il flauto"],
            "docente": "Neri",
            "dataAssegnazione": f"{TODAY}T00:00:00+01:00",
            "dataConsegna": "2026-12-04T00:00:00+01:00",
            "allegati": [],
        }
    ]
    for entry in hass.config_entries.async_entries(DOMAIN):
        for coordinator in entry.runtime_data.coordinators.values():
            await coordinator.async_refresh()
    await hass.async_block_till_done()
    output = _render(hass, content)
    assert "- **Musica** · per venerdì 04/12" in output
    assert "Ripassare il flauto" in output


async def test_news_card(hass: HomeAssistant, mock_api):
    await hass.config.async_set_time_zone("Europe/Rome")
    await _setup(hass)
    content = _card("novita")["content"]
    assert "Nessuna novità per ora" in _render(hass, content)

    hass.states.async_set(
        "event.nuvola_marco_rossi_novita",
        "2026-12-01T07:30:00+00:00",
        {"event_type": "nuovo_voto", "testo": "Arte: 10"},
    )
    output = _render(hass, content)
    assert "📝 **Primo figlio**: Arte: 10" in output
    assert "oggi alle 08:30" in output
    assert "Nessuna novità" not in output


async def test_reminder_automation(hass: HomeAssistant, mock_api):
    await _setup(hass)
    automation = _load(EXAMPLES / "automazioni" / "promemoria-compiti.yaml")

    assert _render(hass, automation["conditions"][0]["value_template"]) == "True"
    message = _render(hass, automation["actions"][0]["data"]["message"])
    assert message == "Inglese: Imparare i colori"


async def test_strike_automation(hass: HomeAssistant, mock_api):
    await _setup(hass)
    automation = _load(EXAMPLES / "automazioni" / "avviso-sciopero.yaml")
    trigger = {"entity_id": "sensor.nuvola_famiglia_bacheca_documenti_non_letti"}

    assert _render(hass, automation["conditions"][0]["value_template"], trigger=trigger) == "True"
    message = _render(hass, automation["actions"][0]["data"]["message"], trigger=trigger)
    assert message == "Sciopero del 4 dicembre"


def _event_state(event_type, **attributes):
    from homeassistant.core import State

    return State("event.x", "2026-12-01T08:00:00+00:00", {"event_type": event_type, **attributes})


async def test_news_automation(hass: HomeAssistant, mock_api):
    await _setup(hass)
    automation = _load(EXAMPLES / "automazioni" / "nuovo-voto.yaml")
    trigger = {
        "to_state": _event_state("nuovo_voto", testo="Arte: 10", materia="Arte"),
    }
    assert _render(hass, automation["actions"][0]["data"]["title"], trigger=trigger) == (
        "📝 Nuovo voto"
    )
    assert _render(hass, automation["actions"][0]["data"]["message"], trigger=trigger) == "Arte: 10"
    trigger["to_state"] = _event_state(
        "nuovo_compito", testo="Compiti di Musica per mercoledì 02/12"
    )
    assert _render(hass, automation["actions"][0]["data"]["title"], trigger=trigger) == (
        "📚 Nuovo compito"
    )


async def test_new_document_automation(hass: HomeAssistant, mock_api):
    await _setup(hass)
    automation = _load(EXAMPLES / "automazioni" / "nuovo-documento.yaml")
    trigger = {"to_state": _event_state("nuovo_documento", testo="Gita al museo")}
    assert (
        _render(hass, automation["actions"][0]["data"]["message"], trigger=trigger)
        == "Gita al museo"
    )
