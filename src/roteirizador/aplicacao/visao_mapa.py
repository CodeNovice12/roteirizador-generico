"""Prepara um plano para ser desenhado em um mapa. Não conhece tela nem biblioteca de mapa."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from roteirizador.aplicacao.relatorio import codigo_rota
from roteirizador.dominio.modelos import DadosEntrada, Local
from roteirizador.dominio.plano import NaoAtendido, Plano, Rota

Posicao = tuple[float, float]  # latitude, longitude


@dataclass(frozen=True)
class PontoMapa:
    local: str
    nome: str
    latitude: float
    longitude: float

    @property
    def posicao(self) -> Posicao:
        return self.latitude, self.longitude


@dataclass(frozen=True)
class ParadaMapa(PontoMapa):
    ordem: int
    volume: float


@dataclass(frozen=True)
class RotaMapa:
    codigo: str  # o mesmo do Excel
    data: date | None
    veiculo: str
    km: float
    custo: float
    ocupacao: float
    paradas: tuple[ParadaMapa, ...]
    trajeto: tuple[Posicao, ...]  # sai da origem e volta a ela


@dataclass(frozen=True)
class NaoAtendidoMapa:
    data: date | None
    local: str
    nome: str
    volume: float
    motivo: str
    posicao: Posicao | None  # None = sem coordenada, não dá para desenhar
    atendido_em_parte: bool  # alguma rota do mesmo dia levou o resto


@dataclass(frozen=True)
class ResumoPlano:
    rotas: int
    km: float
    custo: float
    ocupacao: float
    volume_roteirizado: float
    volume_nao_atendido: float


@dataclass(frozen=True)
class VisaoMapa:
    origem: PontoMapa
    rotas: tuple[RotaMapa, ...]
    nao_atendidos: tuple[NaoAtendidoMapa, ...]
    resumo: ResumoPlano

    @property
    def nao_atendidos_no_mapa(self) -> tuple[NaoAtendidoMapa, ...]:
        return tuple(n for n in self.nao_atendidos if n.posicao is not None)

    @property
    def nao_atendidos_sem_posicao(self) -> tuple[NaoAtendidoMapa, ...]:
        return tuple(n for n in self.nao_atendidos if n.posicao is None)

    @property
    def limites(self) -> tuple[Posicao, Posicao]:
        """Cantos sudoeste e nordeste que enquadram tudo o que é desenhado."""
        pontos = [
            self.origem.posicao,
            *(p for r in self.rotas for p in r.trajeto),
            *(n.posicao for n in self.nao_atendidos_no_mapa),
        ]
        latitudes, longitudes = zip(*pontos)
        return (min(latitudes), min(longitudes)), (max(latitudes), max(longitudes))


def montar_visao(plano: Plano, dados: DadosEntrada) -> VisaoMapa:
    locais = {loc.id: loc for loc in dados.locais}
    origem = locais[plano.origem]
    ponto_origem = PontoMapa(origem.id, origem.nome, origem.latitude, origem.longitude)
    entregues = {(r.data, p.local) for r in plano.rotas for p in r.paradas}
    return VisaoMapa(
        ponto_origem,
        tuple(_rota(i, r, ponto_origem, locais) for i, r in enumerate(plano.rotas, start=1)),
        tuple(_nao_atendido(n, locais[n.local], entregues) for n in plano.nao_atendidos),
        _resumo(plano),
    )


def _rota(numero: int, rota: Rota, origem: PontoMapa, locais: dict[str, Local]) -> RotaMapa:
    paradas = []
    for ordem, parada in enumerate(rota.paradas, start=1):
        local = locais[parada.local]
        paradas.append(
            ParadaMapa(
                local.id, local.nome, local.latitude, local.longitude, ordem, parada.volume
            )
        )
    return RotaMapa(
        codigo_rota(numero), rota.data, rota.veiculo, rota.km, rota.custo, rota.ocupacao,
        tuple(paradas),
        (origem.posicao, *(p.posicao for p in paradas), origem.posicao),
    )


def _nao_atendido(
    falta: NaoAtendido, local: Local, entregues: set[tuple[date | None, str]]
) -> NaoAtendidoMapa:
    return NaoAtendidoMapa(
        falta.data, local.id, local.nome, falta.volume, falta.motivo,
        (local.latitude, local.longitude) if local.tem_coordenada else None,
        (falta.data, local.id) in entregues,
    )


def _resumo(plano: Plano) -> ResumoPlano:
    capacidade = sum(r.capacidade for r in plano.rotas)
    return ResumoPlano(
        len(plano.rotas), plano.km, plano.custo,
        plano.volume_roteirizado / capacidade if capacidade else 0.0,
        plano.volume_roteirizado, plano.volume_nao_atendido,
    )
