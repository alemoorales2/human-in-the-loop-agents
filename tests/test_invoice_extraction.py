import json
from datetime import date
from pathlib import Path

import pytest

RESULTS = Path(__file__).resolve().parent.parent / "invoice-extraction" / "resultados"


@pytest.fixture
def extraer(load, monkeypatch):
    module = load("invoice-extraction", "extraer")
    monkeypatch.setattr(module, "HOY", date(2026, 12, 17))
    return module


@pytest.mark.parametrize("invoice, status", [("A", "APROBADA"), ("B", "REVISION_HUMANA"), ("C", "REVISION_HUMANA")])
def test_recorded_invoices(extraer, invoice, status):
    fields = json.loads((RESULTS / f"factura_{invoice}.json").read_text())["campos"]
    assert extraer.validar(fields)["estado"] == status


@pytest.mark.parametrize("field, value", [("FechaEmision", "2027-01-01"), ("FechaEmision", "2025-01-01"),
                                          ("ImporteTotal", 0), ("NumeroFactura", None)])
def test_business_rules(extraer, field, value):
    fields = json.loads((RESULTS / "factura_A.json").read_text())["campos"]
    fields[field]["valor"] = value
    assert extraer.validar(fields)["estado"] == "REVISION_HUMANA"


def test_field_comparison(load):
    comun = load("invoice-extraction", "comun")
    assert comun.coincide("NombreProveedor", "FERRETERÍA EL ANCLA", "Ferretería El Ancla")
    assert comun.coincide("ImporteTotal", "2359.5", 2359.50)
    assert not comun.coincide("ImporteTotal", None, 10)
