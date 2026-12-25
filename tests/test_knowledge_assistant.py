from conftest import FakeOpenAI, call, response


def test_function_call_round_trip(load, monkeypatch, tmp_path):
    asistente = load("knowledge-assistant", "asistente")
    monkeypatch.setattr(asistente, "TICKETS_FILE", tmp_path / "out" / "tickets.jsonl")
    client = FakeOpenAI([
        response([call("crear_solicitud_soporte", '{"area": "IT", "asunto": "laptop", "prioridad": "P2"}')]),
        response(text="done"),
    ])
    text, trace = asistente.responder(client, "my laptop is broken", "conv")
    assert text == "done"
    assert trace["solicitudes"][0]["resultado"]["primera_respuesta"] == "4 horas laborables"
    assert (tmp_path / "out" / "tickets.jsonl").read_text().count("\n") == 1
    assert client.sent[1]["input"][0]["type"] == "function_call_output"
