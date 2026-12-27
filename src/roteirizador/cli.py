"""Linha de comando. Só traduz argumentos e imprime; a lógica fica em aplicacao."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from datetime import datetime

from roteirizador.adaptadores.cenarios_toml import ler_cenarios
from roteirizador.adaptadores.csv_saida import SaidaCsv
from roteirizador.adaptadores.excel_saida import SaidaExcel
from roteirizador.adaptadores.fabrica import abrir_fonte
from roteirizador.adaptadores.pasta_saida import criar_pasta_saida
from roteirizador.aplicacao.carregar_dados import Problema, ResultadoCarga, carregar_dados
from roteirizador.aplicacao.cenarios import (
    ErroCenario,
    ResultadoCenario,
    comparar_cenarios,
    melhor_cenario,
)
from roteirizador.aplicacao.gerar_rotas import gerar_rotas
from roteirizador.aplicacao.relatorio import codigo_rota, montar_relatorio
from roteirizador.aplicacao.relatorio_cenarios import montar_comparacao
from roteirizador.dominio.modelos import DadosEntrada
from roteirizador.dominio.plano import ErroPlanejamento, Parametros, Plano
from roteirizador.portas.fonte_dados import ErroFonte
from roteirizador.portas.saida import ErroSaida

VARIAVEL_DADOS = "ROTEIRIZADOR_DADOS"
PASTA_PADRAO = "dados"
PASTA_SAIDA = "saidas"
PASTA_CENARIOS = "cenarios"


def main(argv: Sequence[str] | None = None) -> int:
    """Devolve 0 se deu certo, 1 se os dados têm erros, 2 se não deu para ler, planejar ou gravar."""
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
            _gerar(resultado.dados, argumentos)
        elif argumentos.comando == "comparar":
            _comparar(resultado.dados, argumentos)
    except ErroFonte as erro:
        print(f"Não foi possível ler os dados: {erro}", file=sys.stderr)
        return 2
    except ErroPlanejamento as erro:
        print(f"Não foi possível planejar: {erro}", file=sys.stderr)
        return 2
    except ErroCenario as erro:
        print(f"Não foi possível comparar: {erro}", file=sys.stderr)
        return 2
    except ErroSaida as erro:
        print(f"Não foi possível gravar: {erro}", file=sys.stderr)
        return 2
    return 0


def _gerar(dados: DadosEntrada, argumentos: argparse.Namespace) -> None:
    parametros = Parametros(
        origem=argumentos.origem,
        max_paradas=argumentos.max_paradas,
        raio_entre_locais_km=argumentos.raio_km,
        misturar_regioes=not argumentos.separar_regioes,
    )
    plano = gerar_rotas(dados, parametros)
    _imprimir_plano(plano)
    if not argumentos.so_tela:
        tabelas = montar_relatorio(plano, dados, parametros)
        pasta = criar_pasta_saida(argumentos.saida, datetime.now())
        print()
        for saida in (SaidaExcel(), SaidaCsv()):
            print(f"Gravado: {saida.gravar(tabelas, pasta)}")


def _comparar(dados: DadosEntrada, argumentos: argparse.Namespace) -> None:
    resultados = comparar_cenarios(dados, ler_cenarios(argumentos.cenarios))
    _imprimir_comparacao(resultados)
    if argumentos.so_tela:
        return
    pasta = criar_pasta_saida(argumentos.saida, datetime.now())
    print()
    for saida in (SaidaExcel("comparacao.xlsx"), SaidaCsv()):
        print(f"Gravado: {saida.gravar(montar_comparacao(resultados), pasta)}")
    for r in resultados:
        tabelas = montar_relatorio(r.plano, r.dados, r.cenario.parametros)
        print(f"Gravado: {SaidaExcel(f'rotas_{r.cenario.id}.xlsx').gravar(tabelas, pasta)}")


def _analisador() -> argparse.ArgumentParser:
    comum = argparse.ArgumentParser(add_help=False)
    comum.add_argument(
        "--dados",
        help=f"pasta com CSVs ou arquivo .xlsx (senão usa {VARIAVEL_DADOS} ou ./{PASTA_PADRAO})",
    )
    analisador = argparse.ArgumentParser(prog="roteirizador")
    comandos = analisador.add_subparsers(dest="comando", required=True)
    comandos.add_parser("validar", parents=[comum], help="confere os dados de entrada")
    gerar = comandos.add_parser("gerar", parents=[comum], help="gera as rotas e grava o resultado")
    gerar.add_argument("--origem", help="id do ponto de partida (senão, o único local sem demanda)")
    gerar.add_argument("--max-paradas", type=int, default=Parametros.max_paradas)
    gerar.add_argument("--raio-km", type=float, help="maior trecho entre duas entregas seguidas")
    gerar.add_argument("--separar-regioes", action="store_true", help="uma região por rota")
    comparar = comandos.add_parser(
        "comparar", parents=[comum], help="roda vários cenários e mostra lado a lado"
    )
    comparar.add_argument(
        "--cenarios",
        default=PASTA_CENARIOS,
        help=f"pasta com um .toml por cenário (padrão: {PASTA_CENARIOS})",
    )
    for comando in (gerar, comparar):
        comando.add_argument(
            "--saida",
            default=PASTA_SAIDA,
            help=f"onde criar a pasta do resultado (padrão: {PASTA_SAIDA})",
        )
        comando.add_argument("--so-tela", action="store_true", help="mostra sem gravar arquivos")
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
            f"  {codigo_rota(numero)} {rota.veiculo:<8} {rota.ocupacao:>4.0%} "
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


def _imprimir_comparacao(resultados: Sequence[ResultadoCenario]) -> None:
    largura = max(len("Cenário"), *(len(r.cenario.nome) for r in resultados))
    print(f"\n{'Cenário':<{largura}}  Rotas  Ocupação        Km       Custo  Não atendido")
    for r in resultados:
        p = r.plano
        capacidade = sum(rota.capacidade for rota in p.rotas)
        ocupacao = p.volume_roteirizado / capacidade if capacidade else 0
        print(
            f"{r.cenario.nome:<{largura}}  {len(p.rotas):>5}  {ocupacao:>8.0%}  {p.km:>8.1f}"
            f"  {p.custo:>10.2f}  {p.volume_nao_atendido:>12g}"
        )
    print(
        f"\nMelhor: {melhor_cenario(resultados).cenario.nome} "
        "(o mais barato entre os que mais atendem)"
    )
