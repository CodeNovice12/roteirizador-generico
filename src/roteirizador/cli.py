"""Linha de comando. Só traduz argumentos e imprime; a lógica fica em aplicacao."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence

from roteirizador.adaptadores.fabrica import abrir_fonte
from roteirizador.aplicacao.carregar_dados import Problema, ResultadoCarga, carregar_dados
from roteirizador.portas.fonte_dados import ErroFonte

VARIAVEL_DADOS = "ROTEIRIZADOR_DADOS"
PASTA_PADRAO = "dados"


def main(argv: Sequence[str] | None = None) -> int:
    """Devolve 0 se os dados são válidos, 1 se têm erros, 2 se não deu para ler."""
    for saida in (sys.stdout, sys.stderr):
        if hasattr(saida, "reconfigure"):
            saida.reconfigure(errors="replace")

    analisador = argparse.ArgumentParser(prog="roteirizador")
    comandos = analisador.add_subparsers(dest="comando", required=True)
    validar = comandos.add_parser("validar", help="confere os dados de entrada")
    validar.add_argument(
        "--dados",
        help=f"pasta com CSVs ou arquivo .xlsx (senão usa {VARIAVEL_DADOS} ou ./{PASTA_PADRAO})",
    )
    argumentos = analisador.parse_args(argv)

    caminho = argumentos.dados or os.environ.get(VARIAVEL_DADOS) or PASTA_PADRAO
    try:
        resultado = carregar_dados(abrir_fonte(caminho))
    except ErroFonte as erro:
        print(f"Não foi possível ler os dados: {erro}", file=sys.stderr)
        return 2
    _imprimir(resultado)
    return 1 if resultado.erros else 0


def _imprimir(resultado: ResultadoCarga) -> None:
    for problema in (*resultado.erros, *resultado.avisos):
        print(_formatar(problema))
    if resultado.dados is None:
        print(f"\nDados inválidos: {len(resultado.erros)} erro(s), {len(resultado.avisos)} aviso(s).")
        return
    dados = resultado.dados
    volume = sum(d.volume for d in dados.demandas)
    print(
        f"\nDados válidos: {len(dados.locais)} locais, {len(dados.demandas)} demandas "
        f"(volume {volume:g}), {len(dados.veiculos)} tipos de veículo, "
        f"{len(resultado.avisos)} aviso(s)."
    )


def _formatar(problema: Problema) -> str:
    onde = problema.tabela
    if problema.linha is not None:
        onde += f", linha {problema.linha}"
    if problema.campo:
        onde += f", {problema.campo}"
    return f"[{problema.nivel.value.upper()}] {onde}: {problema.mensagem}"
