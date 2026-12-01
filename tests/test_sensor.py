"""Test delle funzioni di supporto dei sensori."""

from __future__ import annotations

import pytest

from custom_components.nuvola.sensor import _amount, _clean_title, _is_due, _payments_attrs


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("30,00\u00a0€", 30.0),
        ("1.250,50 €", 1250.5),
        ("8", 8.0),
        (12.5, 12.5),
        ("", None),
        (None, None),
    ],
)
def test_amount(raw, expected):
    assert _amount({"importo": raw}) == expected


def test_payments_have_numeric_amount():
    data = {
        "payments": [
            {
                "tassa": "Mensa",
                "importo": "30,00\u00a0€",
                "statoPagamento": "DA PAGARE",
                "dataScadenzaRata": "2026-12-15",
            },
            {"tassa": "Gita", "importo": "15,00\u00a0€", "statoPagamento": "PAGATO"},
        ]
    }
    attrs = _payments_attrs(data)

    assert attrs["totale_da_pagare"] == 30.0
    assert attrs["prossima_scadenza"] == "2026-12-15"
    assert attrs["da_pagare"][0]["importo"] == "30,00\u00a0€"
    assert attrs["da_pagare"][0]["importo_euro"] == 30.0


@pytest.mark.parametrize(
    ("state", "due"),
    [
        ("DA PAGARE", True),
        ("NON PAGATO", True),
        ("SCADUTO", True),
        ("", True),
        ("PAGATO", False),
        ("pagato", False),
        ("ESENTE", False),
        ("ESENTE PER MERITO", False),
        ("ESENTE PER REDDITO", False),
        ("RIMBORSO", False),
        ("RIMBORSATO", False),
        ("ANNULLATO", False),
    ],
)
def test_payment_states(state, due):
    assert _is_due({"statoPagamento": state}) is due


def test_exempt_payments_are_not_counted():
    data = {
        "payments": [
            {"importo": "30,00 €", "statoPagamento": "ESENTE PER REDDITO"},
            {"importo": "10,00 €", "statoPagamento": "DA PAGARE"},
        ]
    }
    attrs = _payments_attrs(data)

    assert attrs["totale_da_pagare"] == 10.0
    assert len(attrs["da_pagare"]) == 1
    assert attrs["per_stato"] == {"ESENTE PER REDDITO": 1, "DA PAGARE": 1}


def _payment(title, amount, state, deadline):
    return {
        "tassa": title,
        "importo": amount,
        "statoPagamento": state,
        "dataScadenzaRata": deadline,
    }


def test_overdue_payments(freezer):
    freezer.move_to("2026-12-01 08:00:00")
    data = {
        "payments": [
            {
                "tassa": "Mensa",
                "importo": "30,00 €",
                "statoPagamento": "DA PAGARE",
                "dataScadenzaRata": "2026-11-30",
            },
            {
                "tassa": "Gita",
                "importo": "12,50 €",
                "statoPagamento": "DA PAGARE",
                "dataScadenzaRata": "2026-12-15",
            },
            {
                "tassa": "Vecchia",
                "importo": "5,00 €",
                "statoPagamento": "PAGATO",
                "dataScadenzaRata": "2026-09-01",
            },
        ]
    }
    attrs = _payments_attrs(data)

    assert attrs["scaduti"] == 1
    assert attrs["totale_scaduto"] == 30.0
    assert attrs["prossima_scadenza"] == "2026-11-30"
    assert attrs["giorni_alla_scadenza"] == -1
    assert [(p["tassa"], p["scaduto"]) for p in attrs["da_pagare"]] == [
        ("Mensa", True),
        ("Gita", False),
    ]
    # un pagamento già pagato non è mai "scaduto"
    assert attrs["elenco"][2]["scaduto"] is False


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("GITA PARCO NATURA 2A - 2B (GITA PARCO NATURA 2A - 2B)", "GITA PARCO NATURA 2A - 2B"),
        ("Contributo   scolastico (contributo scolastico)", "Contributo scolastico"),
        ("Contributo (quota obbligatoria)", "Contributo (quota obbligatoria)"),
        ("Semplice", "Semplice"),
        (None, ""),
    ],
)
def test_clean_title(raw, expected):
    assert _clean_title(raw) == expected
