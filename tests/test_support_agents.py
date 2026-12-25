import json

import pytest
from conftest import FakeOpenAI, call, response

CLASSIFICATION = {
    "categoria": "IT", "temas_secundarios": [], "prioridad": "P3", "resumen": "-", "informacion_suficiente": True,
    "datos_faltantes": [], "incidencia_relacionada": None, "requiere_revision_humana": False,
    "motivo_revision": None, "confianza": 0.95,
}
RESOLUTION = {"respuesta": "-", "fuentes": [], "documentacion_suficiente": True, "ticket": None,
              "requiere_revision_humana": False, "motivo_revision": None}


@pytest.mark.parametrize("change, blocked", [
    ({}, False),
    ({"informacion_suficiente": False}, True),
    ({"incidencia_relacionada": "INC-1"}, True),
])
def test_ticket_rule(load, change, blocked):
    allow = load("support-agents", "flujo").regla_tickets({**CLASSIFICATION, **change})
    assert bool(allow("crear_ticket", {})) is blocked
    assert allow("consultar_estado_servicios", {}) is None


@pytest.mark.parametrize("change", [
    {"prioridad": "P1"}, {"categoria": "Seguridad"}, {"confianza": 0.5},
    {"requiere_revision_humana": True, "motivo_revision": "salud"},
])
def test_human_review_gate(load, change):
    flujo = load("support-agents", "flujo")
    assert flujo.motivos_revision(CLASSIFICATION, RESOLUTION) == []
    assert flujo.motivos_revision({**CLASSIFICATION, **change}, RESOLUTION)


def test_blocked_function_is_not_executed(load, monkeypatch):
    soporte = load("support-agents", "soporte")
    executed = []
    monkeypatch.setitem(soporte.FUNCIONES, "crear_ticket", lambda **kw: executed.append(kw))
    client = FakeOpenAI([
        response([call("crear_ticket", '{"area": "IT", "prioridad": "P3", "resumen": "x"}')]),
        response(text=json.dumps(RESOLUTION)),
    ])
    _, trace = soporte.ejecutar_agente(client, "agent", "hello", permitir=lambda name, args: "missing data")
    assert executed == []
    assert trace["llamadas"][0]["bloqueada"]
    assert "missing data" in client.sent[1]["input"][0]["output"]


@pytest.mark.parametrize("change, status", [
    ({}, "respondida"),
    ({"informacion_suficiente": False}, "pendiente_datos"),
    ({"prioridad": "P1"}, "revision_humana"),
])
def test_final_status(load, monkeypatch, change, status):
    flujo = load("support-agents", "flujo")
    outputs = iter([{**CLASSIFICATION, **change}, dict(RESOLUTION)])
    trace = {"llamadas": [], "tokens": 1, "segundos": 0.1}
    monkeypatch.setattr(flujo, "ejecutar_agente", lambda *a, **k: (next(outputs), dict(trace)))
    result = flujo.procesar(None, "request")
    assert result["estado"] == status
    assert (result["acuse"] is not None) is (status == "revision_humana")
