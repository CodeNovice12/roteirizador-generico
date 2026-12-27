from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

from roteirizador.aplicacao.texto import normalizar_nome
from roteirizador.portas.saida import ErroSaida, Formato, TabelaSaida


class SaidaCsv:
    """Um CSV por tabela, no formato que o Excel em português abre direto."""

    def gravar(self, tabelas: tuple[TabelaSaida, ...], pasta: Path) -> Path:
        destino = pasta / "csv"
        try:
            destino.mkdir()
            for tabela in tabelas:
                caminho = destino / f"{normalizar_nome(tabela.nome)}.csv"
                with caminho.open("x", encoding="utf-8-sig", newline="") as arquivo:
                    escritor = csv.writer(arquivo, delimiter=";")
                    escritor.writerow(c.titulo for c in tabela.colunas)
                    for linha in tabela.linhas:
                        escritor.writerow(
                            _texto(v, c.formato) for v, c in zip(linha, tabela.colunas)
                        )
        except OSError as erro:
            raise ErroSaida(f"não consegui gravar em {destino}: {erro}") from erro
        return destino


def _texto(valor: object, formato: Formato) -> str:
    if valor is None:
        return ""
    if isinstance(valor, date):
        return f"{valor:%d/%m/%Y}"
    if isinstance(valor, str):
        # O Excel executaria estes textos como fórmula ao abrir o CSV
        return "'" + valor if valor.startswith(("=", "+", "-", "@", "\t", "\r")) else valor
    if formato is Formato.PERCENTUAL:
        return f"{valor * 100:.1f}%".replace(".", ",")
    if formato is Formato.DECIMAL:
        return f"{valor:.2f}".replace(".", ",")
    return str(valor)
