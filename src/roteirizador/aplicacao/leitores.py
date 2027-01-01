"""Convertem uma célula (texto do CSV ou valor nativo do Excel) em um tipo.

Todos levantam ValueError com mensagem pronta para mostrar à pessoa.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date, datetime

from roteirizador.aplicacao.texto import normalizar_nome

_NUMERO = re.compile(r"[+-]?\d+(\.\d+)?")
_MILHARES = re.compile(r"[+-]?\d{1,3}(\.\d{3}){2,}")
_CEP = re.compile(r"[0-9]{5}-?[0-9]{3}|[0-9]{7}")
_UFS = frozenset(
    "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split()
)


def vazio(valor: object) -> bool:
    return valor is None or (isinstance(valor, str) and not valor.strip())


def ler_texto(valor: object) -> str:
    # O Excel entrega o código 101 como 101.0
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return str(valor).strip()


def ler_id(valor: object) -> str:
    return ler_texto(valor).upper()


def ler_uf(valor: object) -> str:
    uf = ler_id(valor)
    if uf not in _UFS:
        raise ValueError(f"'{valor}' não é uma UF (use a sigla, como SP)")
    return uf


def ler_cep(valor: object) -> str:
    texto = ler_texto(valor)
    # O Excel guarda o CEP como número e perde o zero inicial: sobram 7 dígitos
    digitos = texto.replace("-", "").zfill(8)
    if not _CEP.fullmatch(texto) or digitos < "01000000":  # o menor CEP do país
        raise ValueError(f"'{valor}' não é um CEP (use 8 dígitos, como 01000-123)")
    return f"{digitos[:5]}-{digitos[5:]}"


def ler_numero(valor: object) -> float:
    if isinstance(valor, bool):
        raise ValueError(f"'{valor}' não é um número")
    texto = str(valor).strip() if not isinstance(valor, (int, float)) else repr(valor)
    if isinstance(valor, (int, float)):
        numero = float(valor)
        if numero != numero or numero in (float("inf"), float("-inf")):
            raise ValueError(f"'{texto}' não é um número")
        return numero

    limpo = texto
    if "," in limpo and "." in limpo:
        # O separador que aparece por último é o decimal
        if limpo.rfind(",") > limpo.rfind("."):
            limpo = limpo.replace(".", "").replace(",", ".")
        else:
            limpo = limpo.replace(",", "")
    elif "," in limpo:
        limpo = limpo.replace(",", ".")
    elif _MILHARES.fullmatch(limpo):
        limpo = limpo.replace(".", "")
    if not _NUMERO.fullmatch(limpo):
        raise ValueError(f"'{texto}' não é um número")
    return float(limpo)


def numero_ambiguo(valor: object) -> bool:
    """'1.234' pode ser mil duzentos e trinta e quatro ou 1,234."""
    return isinstance(valor, str) and bool(re.fullmatch(r"[1-9]\d{0,2}\.\d{3}", valor.strip()))


def numero_entre(minimo: float, maximo: float) -> Callable[[object], float]:
    def ler(valor: object) -> float:
        numero = ler_numero(valor)
        if not minimo <= numero <= maximo:
            raise ValueError(f"{numero:g} está fora do intervalo de {minimo:g} a {maximo:g}")
        return numero

    return ler


def ler_nao_negativo(valor: object) -> float:
    numero = ler_numero(valor)
    if numero < 0:
        raise ValueError(f"{numero:g} não pode ser negativo")
    return numero


def ler_positivo(valor: object) -> float:
    numero = ler_numero(valor)
    if numero <= 0:
        raise ValueError(f"{numero:g} precisa ser maior que zero")
    return numero


def ler_inteiro(valor: object) -> int:
    numero = ler_nao_negativo(valor)
    if not numero.is_integer():
        raise ValueError(f"{numero:g} precisa ser um número inteiro")
    return int(numero)


def ler_booleano(valor: object) -> bool:
    if isinstance(valor, bool):
        return valor
    texto = normalizar_nome(ler_texto(valor) if valor != 0 else "0")
    if texto in {"sim", "s", "true", "verdadeiro", "1", "x"}:
        return True
    if texto in {"nao", "n", "false", "falso", "0"}:
        return False
    raise ValueError(f"'{valor}' não é sim ou não")


def ler_data(valor: object) -> date:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    for formato in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            pass
    raise ValueError(f"'{texto}' não é uma data (use 2026-01-31 ou 31/01/2026)")
