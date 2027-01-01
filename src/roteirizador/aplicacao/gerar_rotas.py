"""Caso de uso: transformar dados válidos em um plano de rotas conferido."""

from __future__ import annotations

from collections import defaultdict
from datetime import date

from roteirizador.dominio.conferencia import conferir_plano
from roteirizador.dominio.distancias import MapaDistancias
from roteirizador.dominio.modelos import DadosEntrada
from roteirizador.dominio.plano import (
    ErroPlanejamento,
    NaoAtendido,
    Parada,
    Parametros,
    Plano,
    Rota,
)
from roteirizador.dominio.roteirizacao import Carga, RoteirizadorDia, limites_por_local

SEM_VEICULO = "nenhum veículo da frota é aceito neste local"
FROTA_ESGOTADA = "os veículos aceitos neste local já estão todos em uso no dia"
SEM_COORDENADA = "sem coordenada: endereço ainda não geocodificado"


def gerar_rotas(dados: DadosEntrada, parametros: Parametros = Parametros()) -> Plano:
    origem = _descobrir_origem(dados, parametros)
    locais = {loc.id: loc for loc in dados.locais}
    if not locais[origem].tem_coordenada:
        raise ErroPlanejamento(
            f"o ponto de partida '{origem}' está sem coordenada; informe latitude e longitude"
        )
    limites = limites_por_local(locais, dados.veiculos)
    menor_disponivel = min(
        (v.capacidade for v in dados.veiculos if v.quantidade != 0), default=float("inf")
    )
    roteirizador = RoteirizadorDia(
        origem,
        locais,
        dados.veiculos,
        MapaDistancias(dados.locais, dados.distancias, parametros.fator_estrada),
        parametros,
    )

    rotas: list[Rota] = []
    nao_atendidos: list[NaoAtendido] = []
    for dia, cargas in _cargas_por_dia(dados):
        # Ficam de fora mesmo com distâncias informadas: a posição ainda não é conhecida
        for c in cargas:
            if not locais[c.local].tem_coordenada:
                nao_atendidos.append(NaoAtendido(dia, c.local, c.volume, SEM_COORDENADA))
        rotas_dia, pendentes = roteirizador.planejar(
            [c for c in cargas if locais[c.local].tem_coordenada]
        )
        for r in rotas_dia:
            paradas = tuple(Parada(c.local, c.volume) for c in r.cargas)
            rotas.append(
                Rota(dia, r.veiculo.tipo, r.veiculo.capacidade, paradas, r.km, r.custo[0])
            )
        for c in pendentes:
            motivo = SEM_VEICULO if limites[c.local] < menor_disponivel else FROTA_ESGOTADA
            if menor_disponivel == float("inf"):
                motivo = SEM_VEICULO
            nao_atendidos.append(NaoAtendido(dia, c.local, c.volume, motivo))

    plano = Plano(origem, tuple(rotas), tuple(nao_atendidos))
    falhas = conferir_plano(plano, dados, parametros)
    if falhas:
        raise RuntimeError("plano inconsistente, não use: " + "; ".join(falhas))
    return plano


def _descobrir_origem(dados: DadosEntrada, parametros: Parametros) -> str:
    com_demanda = {d.local for d in dados.demandas if d.volume > 0}
    if parametros.origem is not None:
        origem = parametros.origem.strip().upper()
        if origem not in {loc.id for loc in dados.locais}:
            raise ErroPlanejamento(f"a origem '{origem}' não existe em locais")
        if origem in com_demanda:
            raise ErroPlanejamento(f"a origem '{origem}' não pode ter demanda")
        return origem
    candidatas = [loc.id for loc in dados.locais if loc.id not in com_demanda]
    if len(candidatas) != 1:
        encontrados = ", ".join(candidatas[:5]) or "nenhum"
        raise ErroPlanejamento(
            f"informe a origem: esperava um único local sem demanda (encontrei: {encontrados})"
        )
    return candidatas[0]


def _cargas_por_dia(dados: DadosEntrada) -> list[tuple[date | None, list[Carga]]]:
    """Soma os pedidos do mesmo local no mesmo dia."""
    dias: dict[date | None, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for d in dados.demandas:
        if d.volume > 0:
            dias[d.data][d.local] += d.volume
    if None in dias and len(dias) > 1:
        raise ErroPlanejamento("há demandas com e sem data; preencha todas ou nenhuma")
    return [
        (dia, [Carga(local, volume) for local, volume in dias[dia].items()])
        for dia in sorted(dias, key=lambda d: d or date.min)
    ]
