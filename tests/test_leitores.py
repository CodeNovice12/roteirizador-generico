import pytest

from roteirizador.aplicacao import leitores as l


@pytest.mark.parametrize(
    "entrada, esperado",
    [("1.234,5", 1234.5), ("1,234.5", 1234.5), ("12,5", 12.5), ("12.5", 12.5),
     ("1.234.567", 1234567), ("-22,9", -22.9), (7, 7), (7.5, 7.5)],
)
def test_numero(entrada, esperado):
    assert l.ler_numero(entrada) == esperado


@pytest.mark.parametrize("entrada", ["nan", "inf", "1e5", "#N/D", "1 2", "--1", True, float("nan")])
def test_numero_invalido(entrada):
    with pytest.raises(ValueError):
        l.ler_numero(entrada)


@pytest.mark.parametrize("entrada, esperado", [(101.0, "101"), (" d7 ", "D7"), ("007", "007")])
def test_id(entrada, esperado):
    assert l.ler_id(entrada) == esperado


@pytest.mark.parametrize(
    "entrada, esperado",
    [("Sim", True), ("não", False), (0, False), (1, True), (0.0, False), (1.0, True), (False, False)],
)
def test_booleano(entrada, esperado):
    assert l.ler_booleano(entrada) is esperado


def test_data_invalida():
    with pytest.raises(ValueError):
        l.ler_data("31/02/2026")
