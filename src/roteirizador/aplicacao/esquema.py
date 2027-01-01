"""Formato padrão de entrada: tabelas, colunas e nomes alternativos aceitos."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from roteirizador.aplicacao import leitores as l
from roteirizador.dominio import modelos as m


@dataclass(frozen=True)
class Campo:
    nome: str
    ler: Callable[[object], object]
    obrigatorio: bool = False
    apelidos: tuple[str, ...] = ()
    avisar_ambiguo: bool = False


@dataclass(frozen=True)
class EsquemaTabela:
    nome: str
    modelo: type
    campos: tuple[Campo, ...]
    chave: tuple[str, ...]  # campos que não podem se repetir; vazio = pode repetir
    obrigatoria: bool = False


ESQUEMAS: tuple[EsquemaTabela, ...] = (
    EsquemaTabela(
        "locais",
        m.Local,
        (
            Campo("id", l.ler_id, True, ("codigo", "local", "local_id")),
            Campo("nome", l.ler_texto, True, ("descricao",)),
            Campo("latitude", l.numero_entre(-90, 90), False, ("lat",)),
            Campo("longitude", l.numero_entre(-180, 180), False, ("lng", "lon", "long")),
            Campo("regiao", l.ler_texto),
            Campo("veiculo_maximo", l.ler_id),
            Campo("prioridade", l.ler_inteiro),
            Campo("atendimento_exclusivo", l.ler_booleano, False, ("exclusivo",)),
            Campo("endereco", l.ler_texto),
            Campo("cidade", l.ler_texto),
            Campo("uf", l.ler_uf),
            Campo("cep", l.ler_cep),
        ),
        chave=("id",),
        obrigatoria=True,
    ),
    EsquemaTabela(
        "demandas",
        m.Demanda,
        (
            Campo("local", l.ler_id, True, ("local_id", "id_local", "codigo")),
            Campo("volume", l.ler_nao_negativo, True, ("quantidade", "carga"), True),
            Campo("data", l.ler_data),
        ),
        chave=(),
        obrigatoria=True,
    ),
    EsquemaTabela(
        "veiculos",
        m.Veiculo,
        (
            Campo("tipo", l.ler_id, True, ("veiculo",)),
            Campo("capacidade", l.ler_positivo, True, (), True),
            Campo("quantidade", l.ler_inteiro),
            Campo("custo_fixo", l.ler_nao_negativo, False, (), True),
            Campo("custo_km", l.ler_nao_negativo, False, ("custo_por_km",)),
        ),
        chave=("tipo",),
        obrigatoria=True,
    ),
    EsquemaTabela(
        "distancias",
        m.Distancia,
        (
            Campo("origem", l.ler_id, True),
            Campo("destino", l.ler_id, True),
            Campo("km", l.ler_nao_negativo, True, ("distancia", "distancia_km"), True),
            Campo("minutos", l.ler_nao_negativo, False, ("tempo", "tempo_min")),
        ),
        chave=("origem", "destino"),
    ),
    EsquemaTabela(
        "historico",
        m.ParadaHistorica,
        (
            Campo("rota", l.ler_id, True, ("rota_id",)),
            Campo("ordem", l.ler_inteiro, True, ("sequencia",)),
            Campo("local", l.ler_id, True, ("local_id",)),
        ),
        chave=("rota", "ordem"),
    ),
    EsquemaTabela(
        "fretes",
        m.Frete,
        (
            Campo("local", l.ler_id, True, ("local_id",)),
            Campo("veiculo", l.ler_id, True, ("tipo", "tipo_veiculo")),
            Campo("valor", l.ler_nao_negativo, True, ("frete",), True),
        ),
        chave=("local", "veiculo"),
    ),
)

# (tabela, campo) -> tabela onde o valor precisa existir
REFERENCIAS: dict[tuple[str, str], tuple[str, str]] = {
    ("locais", "veiculo_maximo"): ("veiculos", "tipo"),
    ("demandas", "local"): ("locais", "id"),
    ("distancias", "origem"): ("locais", "id"),
    ("distancias", "destino"): ("locais", "id"),
    ("historico", "local"): ("locais", "id"),
    ("fretes", "local"): ("locais", "id"),
    ("fretes", "veiculo"): ("veiculos", "tipo"),
}
