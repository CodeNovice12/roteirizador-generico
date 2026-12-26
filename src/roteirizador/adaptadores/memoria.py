from __future__ import annotations

from collections.abc import Mapping, Sequence

from roteirizador.portas.fonte_dados import Linha, Tabela


class FonteMemoria:
    """Dados já em memória. Útil para testes e para uma futura API."""

    def __init__(self, tabelas: Mapping[str, Sequence[Mapping[str, object]]]) -> None:
        self._tabelas = tabelas

    def ler(self) -> dict[str, Tabela]:
        saida = {}
        for nome, registros in self._tabelas.items():
            colunas = tuple(dict.fromkeys(c for r in registros for c in r))
            linhas = tuple(Linha(i, dict(r)) for i, r in enumerate(registros, start=1))
            saida[nome] = Tabela(colunas, linhas)
        return saida
