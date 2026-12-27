"""Porta de saída: tabelas prontas para gravar em qualquer formato."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Protocol


class ErroSaida(Exception):
    """Não foi possível gravar o resultado."""


class Formato(Enum):
    TEXTO = "texto"
    DATA = "data"
    INTEIRO = "inteiro"
    DECIMAL = "decimal"
    PERCENTUAL = "percentual"  # 0.85 = 85%


@dataclass(frozen=True)
class Coluna:
    titulo: str
    formato: Formato = Formato.TEXTO


@dataclass(frozen=True)
class TabelaSaida:
    nome: str
    colunas: tuple[Coluna, ...]
    linhas: tuple[tuple[object, ...], ...]
    tem_total: bool = False  # a última linha é o total


class Saida(Protocol):
    def gravar(self, tabelas: tuple[TabelaSaida, ...], pasta: Path) -> Path:
        """Grava dentro da pasta e devolve o caminho criado."""
        ...
