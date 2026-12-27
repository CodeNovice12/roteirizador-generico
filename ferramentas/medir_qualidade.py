"""Mede o roteirizador: distância até a solução ótima e tempo por tamanho.

Uso: python ferramentas/medir_qualidade.py
Os dados são sorteados com semente fixa. O tempo varia conforme o computador.
"""

import itertools
import random
import time

from roteirizador.aplicacao.gerar_rotas import gerar_rotas
from roteirizador.dominio.distancias import MapaDistancias
from roteirizador.dominio.modelos import DadosEntrada, Demanda, Local, Veiculo
from roteirizador.dominio.plano import Parametros

FROTA = (
    Veiculo("VUC", 250, None, 180, 2.1),
    Veiculo("TOCO", 420, None, 260, 2.9),
    Veiculo("TRUCK", 600, None, 350, 3.6),
)
CASOS, LOCAIS_POR_CASO = 60, 7


def sortear(semente: int, n: int, espalhamento: float) -> DadosEntrada:
    s = random.Random(semente)
    base = Local("CD", "Base", -22.9, -47.06)
    locais = [
        Local(
            f"L{i}", f"L{i}",
            base.latitude + s.uniform(-espalhamento, espalhamento),
            base.longitude + s.uniform(-espalhamento, espalhamento),
        )
        for i in range(n)
    ]
    demandas = tuple(Demanda(loc.id, s.uniform(20, 300)) for loc in locais)
    return DadosEntrada((base, *locais), demandas, FROTA)


def custo_otimo(dados: DadosEntrada) -> float:
    """Testa todas as divisões em rotas e todas as ordens. Só viável com poucos locais."""
    km = MapaDistancias(dados.locais, (), Parametros().fator_estrada).km
    itens = dados.demandas

    def custo_da_rota(grupo: list[Demanda]) -> float:
        volume = sum(d.volume for d in grupo)
        servem = [v for v in dados.veiculos if v.capacidade >= volume]
        if not servem:
            return float("inf")
        menor = min(
            sum(km(a, b) for a, b in zip(("CD", *ordem), (*ordem, "CD")))
            for ordem in itertools.permutations([d.local for d in grupo])
        )
        return min(v.custo_fixo + v.custo_km * menor for v in servem)

    # Cada conjunto de locais é um número: o bit i diz se o local i está nele
    total = 1 << len(itens)
    rota = [0.0] + [
        custo_da_rota([d for i, d in enumerate(itens) if conjunto >> i & 1])
        for conjunto in range(1, total)
    ]
    melhor = [0.0] * total
    for conjunto in range(1, total):
        primeiro = conjunto & -conjunto
        parte, menor = conjunto, float("inf")
        while parte:
            if parte & primeiro:
                menor = min(menor, rota[parte] + melhor[conjunto ^ parte])
            parte = (parte - 1) & conjunto
        melhor[conjunto] = menor
    return melhor[-1]


def main() -> None:
    folgas = []
    for semente in range(CASOS):
        dados = sortear(semente, LOCAIS_POR_CASO, 0.2)
        folgas.append(gerar_rotas(dados).custo / custo_otimo(dados) - 1)
    otimos = sum(f < 1e-6 for f in folgas)
    print(f"{CASOS} casos de {LOCAIS_POR_CASO} locais: {otimos} ótimos, "
          f"média {sum(folgas) / CASOS:.2%} acima, pior {max(folgas):.2%} acima")
    for n in (50, 100, 200):
        dados = sortear(1, n, 0.4)
        inicio = time.perf_counter()
        plano = gerar_rotas(dados)
        print(f"{n} locais: {time.perf_counter() - inicio:.1f} s, {len(plano.rotas)} rotas")


if __name__ == "__main__":
    main()
