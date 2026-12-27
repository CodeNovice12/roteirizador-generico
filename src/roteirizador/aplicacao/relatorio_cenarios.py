"""Tabelas da comparação entre cenários. O primeiro é a referência das diferenças."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from roteirizador.aplicacao.cenarios import ResultadoCenario, melhor_cenario
from roteirizador.portas.saida import Coluna, Formato, TabelaSaida

D, I, N, PC = Formato.DATA, Formato.INTEIRO, Formato.DECIMAL, Formato.PERCENTUAL


def montar_comparacao(resultados: Sequence[ResultadoCenario]) -> tuple[TabelaSaida, ...]:
    return (
        _comparacao(resultados),
        _frota(resultados),
        _nao_atendidos(resultados),
        _configuracao(resultados),
    )


def _comparacao(resultados: Sequence[ResultadoCenario]) -> TabelaSaida:
    base = resultados[0].plano
    melhor = melhor_cenario(resultados)
    linhas = []
    for r in resultados:
        p = r.plano
        capacidade = sum(rota.capacidade for rota in p.rotas)
        linhas.append(
            (
                r.cenario.nome,
                len(p.rotas),
                p.km,
                p.custo,
                p.volume_roteirizado / capacidade if capacidade else 0.0,
                p.volume_nao_atendido,
                len({n.local for n in p.nao_atendidos}),
                p.custo / p.volume_roteirizado if p.volume_roteirizado else None,
                p.km - base.km,
                p.custo - base.custo,
                "Melhor" if r is melhor else "",
            )
        )
    colunas = (
        Coluna("Cenário"), Coluna("Rotas", I), Coluna("Km", N), Coluna("Custo", N),
        Coluna("Ocupação", PC), Coluna("Volume não atendido", N),
        Coluna("Locais com falta", I), Coluna("Custo por volume", N),
        Coluna("Km x referência", N), Coluna("Custo x referência", N), Coluna("Destaque"),
    )
    return TabelaSaida("Comparação", colunas, tuple(linhas))


def _frota(resultados: Sequence[ResultadoCenario]) -> TabelaSaida:
    linhas = []
    for r in resultados:
        por_dia = Counter((rota.veiculo, rota.data) for rota in r.plano.rotas)
        for v in r.dados.veiculos:
            usos = [total for (tipo, _), total in por_dia.items() if tipo == v.tipo]
            disponivel = "sem limite" if v.quantidade is None else str(v.quantidade)
            linhas.append((r.cenario.nome, v.tipo, disponivel, max(usos, default=0), sum(usos)))
    colunas = (
        Coluna("Cenário"), Coluna("Veículo"), Coluna("Disponíveis por dia"),
        Coluna("Máximo usado em um dia", I), Coluna("Total de rotas", I),
    )
    return TabelaSaida("Frota", colunas, tuple(linhas))


def _nao_atendidos(resultados: Sequence[ResultadoCenario]) -> TabelaSaida:
    linhas = []
    for r in resultados:
        nomes = {loc.id: loc.nome for loc in r.dados.locais}
        for n in r.plano.nao_atendidos:
            linhas.append((r.cenario.nome, n.data, n.local, nomes[n.local], n.volume, n.motivo))
    colunas = (
        Coluna("Cenário"), Coluna("Data", D), Coluna("Local"), Coluna("Nome"),
        Coluna("Volume", N), Coluna("Motivo"),
    )
    return TabelaSaida("Não atendidos", colunas, tuple(linhas))


def _configuracao(resultados: Sequence[ResultadoCenario]) -> TabelaSaida:
    linhas = []
    for r in resultados:
        p = r.cenario.parametros
        frota = ", ".join(
            f"{tipo}: {'sem limite' if q is None else q}" for tipo, q in r.cenario.frota.items()
        )
        linhas.append(
            (
                r.cenario.nome, r.cenario.descricao, r.plano.origem, p.max_paradas,
                "sem limite" if p.raio_entre_locais_km is None else f"{p.raio_entre_locais_km:g} km",
                "não" if p.misturar_regioes else "sim", p.fator_estrada, frota or "a dos dados",
            )
        )
    colunas = (
        Coluna("Cenário"), Coluna("Descrição"), Coluna("Origem"), Coluna("Máximo de paradas", I),
        Coluna("Raio entre locais"), Coluna("Separa regiões"), Coluna("Fator de estrada", N),
        Coluna("Frota alterada"),
    )
    return TabelaSaida("Configuração", colunas, tuple(linhas))
