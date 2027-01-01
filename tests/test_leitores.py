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


@pytest.mark.parametrize("entrada, esperado", [("SP", "SP"), (" rj ", "RJ")])
def test_uf(entrada, esperado):
    assert l.ler_uf(entrada) == esperado


@pytest.mark.parametrize("entrada", ["XX", "São Paulo", "S", 35])
def test_uf_invalida(entrada):
    with pytest.raises(ValueError, match="UF"):
        l.ler_uf(entrada)


@pytest.mark.parametrize(
    "entrada, esperado",
    [("13000-123", "13000-123"), ("13000123", "13000-123"), (" 01000-123 ", "01000-123"),
     (13000123, "13000-123"), (13000123.0, "13000-123"),
     # O Excel guarda 01000123 como número e perde o zero
     (1000123, "01000-123"), (1000123.0, "01000-123"), ("1000123", "01000-123")],
)
def test_cep(entrada, esperado):
    assert l.ler_cep(entrada) == esperado


@pytest.mark.parametrize(
    "entrada", ["123", "123456", "130001234", "1300-0123", "1000-123", "abcde-fgh", 13000.5, -1000123, True,
                "00000-000", "0000123"]
)
def test_cep_invalido(entrada):
    with pytest.raises(ValueError, match="CEP"):
        l.ler_cep(entrada)
