"""Transforma um plano nas tabelas que a pessoa recebe. Não sabe gravar arquivo."""

from __future__ import annotations

from collections import defaultdict
from datetime import date

from roteirizador.dominio.distancias import MapaDistancias
from roteirizador.dominio.modelos import DadosEntrada
from roteirizador.dominio.plano import Parametros, Plano
from roteirizador.portas.saida import Coluna, Formato, TabelaSaida

TOLERANCIA = 1e-3
D, I, N, PC = Formato.DATA, Formato.INTEIRO, Formato.DECIMAL, Formato.PERCENTUAL


def codigo_rota(numero: int) -> str:
    return f"R{numero:02d}"


def montar_relatorio(
    plano: Plano, dados: DadosEntrada, parametros: Parametros
) -> tuple[TabelaSaida, ...]:
    return (
        _resumo(plano),
        _rotas(plano, dados, parametros),
        _paradas(plano, dados, parametros),
        _nao_atendidos(plano, dados),
        _validacao(plano, dados),
    )


def _mapa(dados: DadosEntrada, parametros: Parametros) -> MapaDistancias:
    return MapaDistancias(dados.locais, dados.distancias, parametros.fator_estrada)


def _resumo(plano: Plano) -> TabelaSaida:
    def linha(titulo, rotas, faltas):
        volume = sum(r.volume for r in rotas)
        capacidade = sum(r.capacidade for r in rotas)
        return (
            titulo,
            len(rotas),
            sum(len(r.paradas) for r in rotas),
            volume,
            sum(n.volume for n in faltas),
            volume / capacidade if capacidade else 0.0,
            sum(r.km for r in rotas),
            sum(r.custo for r in rotas),
        )

    dias = sorted({x.data for x in (*plano.rotas, *plano.nao_atendidos)}, key=_ordem_data)
    linhas = [
        linha(
            f"{dia:%d/%m/%Y}" if dia else "Sem data",
            [r for r in plano.rotas if r.data == dia],
            [n for n in plano.nao_atendidos if n.data == dia],
        )
        for dia in dias
    ]
    linhas.append(linha("Total", plano.rotas, plano.nao_atendidos))
    colunas = (
        Coluna("Dia"), Coluna("Rotas", I), Coluna("Paradas", I), Coluna("Volume roteirizado", N),
        Coluna("Volume não atendido", N), Coluna("Ocupação", PC), Coluna("Km", N), Coluna("Custo", N),
    )
    return TabelaSaida("Resumo", colunas, tuple(linhas), tem_total=True)


def _rotas(plano: Plano, dados: DadosEntrada, parametros: Parametros) -> TabelaSaida:
    mapa = _mapa(dados, parametros)
    linhas = tuple(
        (
            codigo_rota(i), r.data, r.veiculo, len(r.paradas), r.volume, r.capacidade, r.ocupacao,
            r.km, mapa.km(r.paradas[-1].local, plano.origem), r.custo,
            " > ".join([plano.origem, *(p.local for p in r.paradas), plano.origem]),
        )
        for i, r in enumerate(plano.rotas, start=1)
    )
    colunas = (
        Coluna("Rota"), Coluna("Data", D), Coluna("Veículo"), Coluna("Paradas", I),
        Coluna("Volume", N), Coluna("Capacidade", N), Coluna("Ocupação", PC), Coluna("Km total", N),
        Coluna("Km da volta", N), Coluna("Custo", N), Coluna("Trajeto"),
    )
    return TabelaSaida("Rotas", colunas, linhas)


def _paradas(plano: Plano, dados: DadosEntrada, parametros: Parametros) -> TabelaSaida:
    mapa = _mapa(dados, parametros)
    locais = {loc.id: loc for loc in dados.locais}
    linhas = []
    for i, rota in enumerate(plano.rotas, start=1):
        anterior = plano.origem
        for ordem, parada in enumerate(rota.paradas, start=1):
            local = locais[parada.local]
            linhas.append(
                (
                    codigo_rota(i), rota.data, rota.veiculo, ordem, local.id, local.nome,
                    local.regiao, parada.volume, mapa.km(anterior, local.id),
                )
            )
            anterior = local.id
    colunas = (
        Coluna("Rota"), Coluna("Data", D), Coluna("Veículo"), Coluna("Ordem", I), Coluna("Local"),
        Coluna("Nome"), Coluna("Região"), Coluna("Volume", N), Coluna("Km desde a anterior", N),
    )
    return TabelaSaida("Paradas", colunas, tuple(linhas))


def _nao_atendidos(plano: Plano, dados: DadosEntrada) -> TabelaSaida:
    locais = {loc.id: loc for loc in dados.locais}
    linhas = tuple(
        (n.data, n.local, locais[n.local].nome, locais[n.local].prioridade, n.volume, n.motivo)
        for n in plano.nao_atendidos
    )
    colunas = (
        Coluna("Data", D), Coluna("Local"), Coluna("Nome"), Coluna("Prioridade", I),
        Coluna("Volume", N), Coluna("Motivo"),
    )
    return TabelaSaida("Não atendidos", colunas, linhas)


def _validacao(plano: Plano, dados: DadosEntrada) -> TabelaSaida:
    """Pedido vem da entrada; roteirizado e não atendido vêm do plano. Precisam fechar."""
    pedido: dict[tuple, float] = defaultdict(float)
    roteirizado: dict[tuple, float] = defaultdict(float)
    faltou: dict[tuple, float] = defaultdict(float)
    for d in dados.demandas:
        pedido[d.data, d.local] += d.volume
    for r in plano.rotas:
        for p in r.paradas:
            roteirizado[r.data, p.local] += p.volume
    for n in plano.nao_atendidos:
        faltou[n.data, n.local] += n.volume

    def linha(dia, local, a, b, c):
        diferenca = a - b - c
        if abs(diferenca) <= TOLERANCIA:
            diferenca = 0.0
        return (dia, local, a, b, c, diferenca, "OK" if diferenca == 0 else "ERRO")

    chaves = sorted({*pedido, *roteirizado, *faltou}, key=lambda k: (_ordem_data(k[0]), k[1]))
    linhas = [linha(*k, pedido[k], roteirizado[k], faltou[k]) for k in chaves]
    linhas.append(
        linha(None, "Total", sum(pedido.values()), sum(roteirizado.values()), sum(faltou.values()))
    )
    colunas = (
        Coluna("Data", D), Coluna("Local"), Coluna("Volume pedido", N), Coluna("Roteirizado", N),
        Coluna("Não atendido", N), Coluna("Diferença", N), Coluna("Situação"),
    )
    return TabelaSaida("Validação", colunas, tuple(linhas), tem_total=True)


def _ordem_data(dia: date | None) -> date:
    return dia or date.min
