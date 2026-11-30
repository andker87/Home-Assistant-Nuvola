"""Test delle funzioni di supporto dei sensori."""

from __future__ import annotations

import pytest

from custom_components.nuvola.sensor import _amount, _payments_attrs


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
