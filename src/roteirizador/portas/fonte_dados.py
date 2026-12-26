"""Porta de entrada: o que qualquer fonte de dados precisa oferecer."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol


class ErroFonte(Exception):
    """A fonte não pôde ser lida (arquivo ausente, corrompido, formato inválido)."""


@dataclass(frozen=True)
class Linha:
    numero: int  # posição na origem, para a pessoa achar o erro no arquivo
    valores: Mapping[str, object]


@dataclass(frozen=True)
class Tabela:
    colunas: tuple[str, ...]
    linhas: tuple[Linha, ...]


class FonteDados(Protocol):
    def ler(self) -> Mapping[str, Tabela]:
        """Devolve as tabelas encontradas, pelo nome. Nunca altera a origem."""
        ...
