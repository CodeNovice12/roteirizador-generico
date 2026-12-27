"""Parâmetros do planejamento e o plano de rotas resultante."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


class ErroPlanejamento(Exception):
    """Os dados são válidos, mas não permitem planejar do jeito pedido."""


@dataclass(frozen=True)
class Parametros:
    origem: str | None = None  # None = o único local sem demanda
    max_paradas: int = 10
    raio_entre_locais_km: float | None = None  # maior trecho entre duas entregas seguidas
    misturar_regioes: bool = True
    fator_estrada: float = 1.3  # quanto a estrada é mais longa que a linha reta
    tentativas: int = 30

    def __post_init__(self) -> None:
        if self.max_paradas < 1:
            raise ErroPlanejamento("o máximo de paradas precisa ser pelo menos 1")
        if self.raio_entre_locais_km is not None and self.raio_entre_locais_km <= 0:
            raise ErroPlanejamento("o raio entre locais precisa ser maior que zero")
        if self.fator_estrada < 1:
            raise ErroPlanejamento("o fator de estrada precisa ser pelo menos 1")
        if self.tentativas < 1:
            raise ErroPlanejamento("o número de tentativas precisa ser pelo menos 1")


@dataclass(frozen=True)
class Parada:
    local: str
    volume: float


@dataclass(frozen=True)
class Rota:
    data: date | None
    veiculo: str
    capacidade: float
    paradas: tuple[Parada, ...]
    km: float  # inclui a volta à origem
    custo: float

    @property
    def volume(self) -> float:
        return sum(p.volume for p in self.paradas)

    @property
    def ocupacao(self) -> float:
        return self.volume / self.capacidade


@dataclass(frozen=True)
class NaoAtendido:
    data: date | None
    local: str
    volume: float
    motivo: str


@dataclass(frozen=True)
class Plano:
    origem: str
    rotas: tuple[Rota, ...]
    nao_atendidos: tuple[NaoAtendido, ...]

    @property
    def km(self) -> float:
        return sum(r.km for r in self.rotas)

    @property
    def custo(self) -> float:
        return sum(r.custo for r in self.rotas)

    @property
    def volume_roteirizado(self) -> float:
        return sum(r.volume for r in self.rotas)

    @property
    def volume_nao_atendido(self) -> float:
        return sum(n.volume for n in self.nao_atendidos)
