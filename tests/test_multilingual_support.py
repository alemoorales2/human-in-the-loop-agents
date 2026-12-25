import pytest


@pytest.fixture
def asistente(load):
    return load("multilingual-support", "asistente")


@pytest.mark.parametrize("text, code", [
    ("la commande CE-50342", "CE-50342"), ("la commande CE 50342 mais", "CE-50342"),
    ("order C.E. 50342", "CE-50342"), ("no code here", None),
])
def test_order_code(asistente, text, code):
    assert asistente.codigo_pedido(text) == code


def test_word_error_rate(asistente):
    assert asistente.wer("hola qué tal", "Hola, ¿qué tal?") == 0
    assert asistente.wer("uno dos tres cuatro", "uno dos tres") == 0.25
    assert asistente.wer("au 06 12 34", "au 061234", unir_numeros=True) == 0


def test_key_data_is_found_once(asistente):
    found = asistente.datos_clave("Order CE-48213, call 07700 900123 or a@example.com in 3 days")
    assert found == ["CE-48213", "a@example.com", "07700 900123", "3"]
