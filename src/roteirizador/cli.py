"""Linha de comando. Só traduz argumentos e imprime; a lógica fica em aplicacao."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence

from roteirizador.adaptadores.fabrica import abrir_fonte
from roteirizador.aplicacao.carregar_dados import Problema, ResultadoCarga, carregar_dados
from roteirizador.aplicacao.gerar_rotas import gerar_rotas
from roteirizador.dominio.plano import ErroPlanejamento, Parametros, Plano
from roteirizador.portas.fonte_dados import ErroFonte

VARIAVEL_DADOS = "ROTEIRIZADOR_DADOS"
PASTA_PADRAO = "dados"


def main(argv: Sequence[str] | None = None) -> int:
    """Devolve 0 se deu certo, 1 se os dados têm erros, 2 se não deu para ler ou planejar."""
    for saida in (sys.stdout, sys.stderr):
        if hasattr(saida, "reconfigure"):
            saida.reconfigure(errors="replace")

    argumentos = _analisador().parse_args(argv)
    caminho = argumentos.dados or os.environ.get(VARIAVEL_DADOS) or PASTA_PADRAO
    try:
        resultado = carregar_dados(abrir_fonte(caminho))
        _imprimir_validacao(resultado)
        if resultado.dados is None:
            return 1
        if argumentos.comando == "gerar":
            parametros = Parametros(
                origem=argumentos.origem,
                max_paradas=argumentos.max_paradas,
                raio_entre_locais_km=argumentos.raio_km,
                misturar_regioes=not argumentos.separar_regioes,
            )
            _imprimir_plano(gerar_rotas(resultado.dados, parametros))
    except ErroFonte as erro:
        print(f"Não foi possível ler os dados: {erro}", file=sys.stderr)
        return 2
    except ErroPlanejamento as erro:
        print(f"Não foi possível planejar: {erro}", file=sys.stderr)
        return 2
    return 0


def _analisador() -> argparse.ArgumentParser:
    comum = argparse.ArgumentParser(add_help=False)
    comum.add_argument(
        "--dados",
        help=f"pasta com CSVs ou arquivo .xlsx (senão usa {VARIAVEL_DADOS} ou ./{PASTA_PADRAO})",
    )
    analisador = argparse.ArgumentParser(prog="roteirizador")
    comandos = analisador.add_subparsers(dest="comando", required=True)
    comandos.add_parser("validar", parents=[comum], help="confere os dados de entrada")
    gerar = comandos.add_parser("gerar", parents=[comum], help="gera e mostra as rotas")
    gerar.add_argument("--origem", help="id do ponto de partida (senão, o único local sem demanda)")
    gerar.add_argument("--max-paradas", type=int, default=Parametros.max_paradas)
    gerar.add_argument("--raio-km", type=float, help="maior trecho entre duas entregas seguidas")
    gerar.add_argument("--separar-regioes", action="store_true", help="uma região por rota")
    return analisador


def _imprimir_validacao(resultado: ResultadoCarga) -> None:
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


def _imprimir_plano(plano: Plano) -> None:
    dia_atual: object = object()
    for numero, rota in enumerate(plano.rotas, start=1):
        if rota.data != dia_atual:
            dia_atual = rota.data
            print(f"\n{rota.data:%d/%m/%Y}" if rota.data else "\nSem data")
        caminho = " > ".join(f"{p.local} ({p.volume:g})" for p in rota.paradas)
        print(
            f"  R{numero:02d} {rota.veiculo:<8} {rota.ocupacao:>4.0%} "
            f"{rota.km:>7.1f} km {rota.custo:>9.2f}  {plano.origem} > {caminho} > {plano.origem}"
        )
    if plano.nao_atendidos:
        print("\nNão atendidos")
        for n in plano.nao_atendidos:
            dia = f"{n.data:%d/%m/%Y} " if n.data else ""
            print(f"  {dia}{n.local}: {n.volume:g} - {n.motivo}")
    print(
        f"\nTotal: {len(plano.rotas)} rotas, {plano.km:.1f} km, custo {plano.custo:.2f}, "
        f"volume {plano.volume_roteirizado:g} roteirizado e "
        f"{plano.volume_nao_atendido:g} não atendido."
    )
