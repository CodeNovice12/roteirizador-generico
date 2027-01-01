"""Conceitos do negócio. Não conhecem arquivo, tela nem biblioteca externa."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Local:
    id: str
    nome: str
    latitude: float | None = None  # None nas duas = endereço ainda não geocodificado
    longitude: float | None = None
    regiao: str | None = None
    veiculo_maximo: str | None = None
    prioridade: int = 0
    atendimento_exclusivo: bool = False
    endereco: str | None = None
    cidade: str | None = None
    uf: str | None = None
    cep: str | None = None

    @property
    def tem_coordenada(self) -> bool:
        return self.latitude is not None and self.longitude is not None


@dataclass(frozen=True)
class Demanda:
    local: str
    volume: float
    data: date | None = None


@dataclass(frozen=True)
class Veiculo:
    tipo: str
    capacidade: float
    quantidade: int | None = None  # None = sem limite informado
    custo_fixo: float = 0.0
    custo_km: float = 0.0


@dataclass(frozen=True)
class Distancia:
    origem: str
    destino: str
    km: float
    minutos: float | None = None


@dataclass(frozen=True)
class ParadaHistorica:
    rota: str
    ordem: int
    local: str


@dataclass(frozen=True)
class Frete:
    local: str
    veiculo: str
    valor: float


@dataclass(frozen=True)
class DadosEntrada:
    """Conjunto completo e já validado, pronto para gerar rotas."""

    locais: tuple[Local, ...]
    demandas: tuple[Demanda, ...]
    veiculos: tuple[Veiculo, ...]
    distancias: tuple[Distancia, ...] = ()
    historico: tuple[ParadaHistorica, ...] = ()
    fretes: tuple[Frete, ...] = ()
