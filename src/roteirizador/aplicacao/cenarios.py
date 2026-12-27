"""Caso de uso: rodar os mesmos dados com configurações diferentes."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

from roteirizador.aplicacao.gerar_rotas import gerar_rotas
from roteirizador.dominio.modelos import DadosEntrada
from roteirizador.dominio.plano import ErroPlanejamento, Parametros, Plano

ILIMITADA = "ilimitada"


class ErroCenario(Exception):
    """A configuração de um cenário não pode ser usada."""


@dataclass(frozen=True)
class Cenario:
    id: str
    nome: str
    descricao: str = ""
    parametros: Parametros = Parametros()
    frota: Mapping[str, int | None] = field(default_factory=dict)  # None = sem limite


@dataclass(frozen=True)
class ResultadoCenario:
    cenario: Cenario
    dados: DadosEntrada  # com a frota do cenário
    plano: Plano


def interpretar_cenario(id: str, conteudo: Mapping[str, object]) -> Cenario:
    """Converte a configuração lida. Opção desconhecida é erro: evita que um nome
    digitado errado seja ignorado e o cenário saia igual à base."""
    _so_conhecidas(id, "", conteudo, {"nome", "descricao", "rotas", "frota"})
    rotas = _secao(id, conteudo, "rotas")
    frota = _secao(id, conteudo, "frota")

    leitores = {
        "origem": ("origem", _texto),
        "max_paradas": ("max_paradas", _inteiro),
        "raio_entre_locais_km": ("raio_entre_locais_km", _numero),
        "separar_regioes": ("misturar_regioes", lambda v: not _booleano(v)),
        "fator_estrada": ("fator_estrada", _numero),
        "tentativas": ("tentativas", _inteiro),
    }
    _so_conhecidas(id, "rotas.", rotas, set(leitores))
    opcoes = {}
    for nome, valor in rotas.items():
        destino, ler = leitores[nome]
        opcoes[destino] = _converter(id, f"rotas.{nome}", ler, valor)
    quantidades: dict[str, int | None] = {}
    for tipo, valor in frota.items():
        chave = tipo.strip().upper()
        if chave in quantidades:
            raise ErroCenario(f"cenário '{id}': frota.{chave} repetido")
        quantidades[chave] = _converter(id, f"frota.{tipo}", _quantidade, valor)

    try:
        parametros = Parametros(**opcoes)
    except ErroPlanejamento as erro:
        raise ErroCenario(f"cenário '{id}': {erro}") from erro
    return Cenario(
        id,
        _converter(id, "nome", _texto, conteudo.get("nome", id)),
        _converter(id, "descricao", _texto, conteudo.get("descricao", "-")),
        parametros,
        quantidades,
    )


def comparar_cenarios(
    dados: DadosEntrada, cenarios: Sequence[Cenario]
) -> tuple[ResultadoCenario, ...]:
    if not cenarios:
        raise ErroCenario("nenhum cenário para comparar")
    nomes = [c.nome.casefold() for c in cenarios]
    repetido = next((c.nome for c in cenarios if nomes.count(c.nome.casefold()) > 1), None)
    if repetido:
        raise ErroCenario(f"mais de um cenário com o nome '{repetido}'")

    ajustados = [(c, _com_frota(dados, c)) for c in cenarios]  # falha antes de calcular
    resultados = []
    for cenario, dados_cenario in ajustados:
        try:
            plano = gerar_rotas(dados_cenario, cenario.parametros)
        except ErroPlanejamento as erro:
            raise ErroCenario(f"cenário '{cenario.id}': {erro}") from erro
        resultados.append(ResultadoCenario(cenario, dados_cenario, plano))
    return tuple(resultados)


def melhor_cenario(resultados: Sequence[ResultadoCenario]) -> ResultadoCenario:
    """O mais barato entre os que mais atendem. Deixar entrega para trás não é economia."""
    return min(
        resultados,
        key=lambda r: (
            round(r.plano.volume_nao_atendido, 3),
            round(r.plano.custo, 2),
            round(r.plano.km, 3),
        ),
    )


def _com_frota(dados: DadosEntrada, cenario: Cenario) -> DadosEntrada:
    conhecidos = {v.tipo for v in dados.veiculos}
    for tipo in cenario.frota:
        if tipo not in conhecidos:
            raise ErroCenario(f"cenário '{cenario.id}': o veículo '{tipo}' não existe nos dados")
    return replace(
        dados,
        veiculos=tuple(
            replace(v, quantidade=cenario.frota.get(v.tipo, v.quantidade)) for v in dados.veiculos
        ),
    )


def _so_conhecidas(id: str, prefixo: str, secao: Mapping[str, object], conhecidas: set[str]):
    for nome in secao:
        if nome not in conhecidas:
            opcoes = ", ".join(sorted(conhecidas))
            raise ErroCenario(
                f"cenário '{id}': opção '{prefixo}{nome}' desconhecida (aceitas: {opcoes})"
            )


def _secao(id: str, conteudo: Mapping[str, object], nome: str) -> Mapping[str, object]:
    secao = conteudo.get(nome, {})
    if not isinstance(secao, Mapping):
        raise ErroCenario(f"cenário '{id}': '{nome}' precisa ser uma seção [{nome}]")
    return secao


def _converter(id: str, nome: str, ler, valor):
    try:
        return ler(valor)
    except ValueError as erro:
        raise ErroCenario(f"cenário '{id}': {nome} {erro}") from erro


def _texto(valor: object) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError("precisa ser um texto")
    return valor.strip()


def _booleano(valor: object) -> bool:
    if not isinstance(valor, bool):
        raise ValueError("precisa ser true ou false")
    return valor


def _numero(valor: object) -> float:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not abs(valor) < 1e9:
        raise ValueError("precisa ser um número")
    return float(valor)


def _inteiro(valor: object) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise ValueError("precisa ser um número inteiro")
    return valor


def _quantidade(valor: object) -> int | None:
    if isinstance(valor, str) and valor.strip().lower() == ILIMITADA:
        return None
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 0:
        raise ValueError(f'precisa ser um inteiro a partir de 0 ou "{ILIMITADA}"')
    return valor
