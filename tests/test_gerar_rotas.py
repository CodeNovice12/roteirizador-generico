import itertools
import random
from dataclasses import replace
from datetime import date

import pytest

from roteirizador.aplicacao.gerar_rotas import (
    FROTA_ESGOTADA,
    SEM_COORDENADA,
    SEM_VEICULO,
    gerar_rotas,
)
from roteirizador.dominio.conferencia import conferir_plano
from roteirizador.dominio.modelos import DadosEntrada, Demanda, Distancia, Local, Veiculo
from roteirizador.dominio.plano import ErroPlanejamento, Parada, Parametros, Plano, Rota

VAN = Veiculo("VAN", 100, None, 50, 1)
TRUCK = Veiculo("TRUCK", 500, None, 200, 2)


def local(id, x=0.0, **extras):
    return Local(id, id, -22.0, -47.0 + x, **extras)


def dados(locais, volumes, veiculos=(VAN, TRUCK), distancias=(), dia=None):
    return DadosEntrada(
        locais=(local("CD"), *locais),
        demandas=tuple(Demanda(k, v, dia) for k, v in volumes.items()),
        veiculos=tuple(veiculos),
        distancias=tuple(distancias),
    )


def trajetos(plano):
    return sorted(sorted(p.local for p in r.paradas) for r in plano.rotas)


def test_volta_a_origem_conta_no_km_e_no_custo():
    d = dados(
        [local("A", 0.1)], {"A": 10}, [VAN],
        [Distancia("CD", "A", 10), Distancia("A", "CD", 15)],
    )
    rota = gerar_rotas(d).rotas[0]
    assert rota.km == 25
    assert rota.custo == 50 + 25


def test_carga_maior_que_o_veiculo_vira_mais_viagens():
    plano = gerar_rotas(dados([local("A", 0.1)], {"A": 250}, [VAN]))
    assert sorted(r.volume for r in plano.rotas) == [50, 100, 100]
    assert plano.nao_atendidos == ()


def test_frota_e_o_limite_e_a_sobra_aparece_com_motivo():
    frota = [Veiculo("VAN", 100, 2)]
    plano = gerar_rotas(dados([local("A", 0.1)], {"A": 250}, frota))
    assert len(plano.rotas) == 2
    sobra = plano.nao_atendidos[0]
    assert (sobra.local, sobra.volume, sobra.motivo) == ("A", 50, FROTA_ESGOTADA)


def test_frota_se_renova_a_cada_dia():
    d = DadosEntrada(
        locais=(local("CD"), local("A", 0.1)),
        demandas=(Demanda("A", 100, date(2026, 1, 2)), Demanda("A", 100, date(2026, 1, 1))),
        veiculos=(Veiculo("VAN", 100, 1),),
    )
    plano = gerar_rotas(d)
    assert [r.data.day for r in plano.rotas] == [1, 2]
    assert plano.nao_atendidos == ()


def test_local_sem_veiculo_permitido():
    d = dados(
        [local("A", 0.1, veiculo_maximo="VAN"), local("B", 0.2)],
        {"A": 10, "B": 10},
        [Veiculo("VAN", 100, 0), Veiculo("TRUCK", 500, 1)],
    )
    plano = gerar_rotas(d)
    assert trajetos(plano) == [["B"]]
    assert [(n.local, n.motivo) for n in plano.nao_atendidos] == [("A", SEM_VEICULO)]


def test_falta_de_frota_preserva_o_local_prioritario():
    d = dados(
        [local("A", 0.1), local("Z", 0.3, prioridade=5)],
        {"A": 80, "Z": 80},
        [Veiculo("VAN", 100, 1)],
    )
    assert [n.local for n in gerar_rotas(d).nao_atendidos] == ["A"]


def test_atendimento_exclusivo_e_regioes():
    locais = [local("A", 0.10, regiao="N"), local("B", 0.11, regiao="N"), local("C", 0.12, regiao="S")]
    volumes = {"A": 10, "B": 10, "C": 10}
    assert trajetos(gerar_rotas(dados(locais, volumes))) == [["A", "B", "C"]]
    separado = gerar_rotas(dados(locais, volumes), Parametros(misturar_regioes=False))
    assert trajetos(separado) == [["A", "B"], ["C"]]
    locais[0] = local("A", 0.10, atendimento_exclusivo=True)
    assert trajetos(gerar_rotas(dados(locais, volumes))) == [["A"], ["B", "C"]]


def test_max_paradas_e_raio():
    locais = [local("A", 0.1), local("B", 0.11), local("C", 0.5)]
    volumes = {"A": 1, "B": 1, "C": 1}
    assert len(gerar_rotas(dados(locais, volumes), Parametros(max_paradas=1)).rotas) == 3
    plano = gerar_rotas(dados(locais, volumes), Parametros(raio_entre_locais_km=5))
    assert trajetos(plano) == [["A", "B"], ["C"]]


def test_pedidos_do_mesmo_local_no_mesmo_dia_sao_somados():
    d = DadosEntrada((local("CD"), local("A", 0.1)), (Demanda("A", 10), Demanda("A", 20)), (VAN,))
    assert [p.volume for p in gerar_rotas(d).rotas[0].paradas] == [30]


def test_origem():
    d = dados([local("A", 0.1), local("B", 0.2)], {"A": 1})
    with pytest.raises(ErroPlanejamento, match="informe a origem"):
        gerar_rotas(d)
    assert gerar_rotas(d, Parametros(origem="b")).origem == "B"
    with pytest.raises(ErroPlanejamento, match="não existe"):
        gerar_rotas(d, Parametros(origem="X"))
    with pytest.raises(ErroPlanejamento, match="não pode ter demanda"):
        gerar_rotas(d, Parametros(origem="A"))


def test_datas_misturadas():
    d = DadosEntrada(
        (local("CD"), local("A", 0.1)), (Demanda("A", 1), Demanda("A", 1, date(2026, 1, 1))), (VAN,)
    )
    with pytest.raises(ErroPlanejamento, match="com e sem data"):
        gerar_rotas(d)


def sortear(semente):
    s = random.Random(semente)
    veiculos = [
        Veiculo(f"V{i}", cap, s.choice([None, 0, 1, 2, 4]), s.choice([0, 100]), s.choice([0, 1, 2.5]))
        for i, cap in enumerate(s.sample([80, 150, 300, 600], s.randint(1, 4)))
    ]
    locais = [
        Local(
            f"L{i}", "x", -22 + s.random(), -47 + s.random(), s.choice(["N", "S", None]),
            s.choice([None, None, s.choice(veiculos).tipo]), s.choice([0, 0, 1, 2]), s.random() < 0.1,
        )
        for i in range(s.randint(1, 14))
    ]
    dias = s.choice([[None], [date(2026, 1, 1), date(2026, 1, 2)]])
    demandas = [
        Demanda(loc.id, round(s.uniform(0.1, 700), 2), s.choice(dias))
        for loc in locais for _ in range(s.randint(1, 2))
    ]
    distancias = [
        Distancia(a.id, b.id, round(s.uniform(1, 90), 1))
        for a, b in itertools.permutations(locais, 2) if s.random() < 0.3
    ]
    p = Parametros(
        max_paradas=s.randint(1, 8), raio_entre_locais_km=s.choice([None, 20, 60]),
        misturar_regioes=s.random() < 0.5, tentativas=5,
    )
    d = DadosEntrada((local("CD"), *locais), tuple(demandas), tuple(veiculos), tuple(distancias))
    return d, p


@pytest.mark.parametrize("semente", range(150))
def test_planos_sorteados_respeitam_todas_as_regras(semente):
    d, p = sortear(semente)
    plano = gerar_rotas(d, p)
    assert conferir_plano(plano, d, p) == []
    assert plano == gerar_rotas(d, p)  # mesma entrada, mesmo resultado


def test_conferencia_percebe_local_que_sumiu():
    d = dados([local("A", 0.1), local("B", 0.5)], {"A": 100, "B": 100}, [VAN])
    plano = gerar_rotas(d)
    incompleto = type(plano)(plano.origem, plano.rotas[1:], ())
    assert any("volume não fecha" in f for f in conferir_plano(incompleto, d, Parametros()))


def sem_coordenada(id, **extras):
    return Local(id, id, endereco="Rua Inventada, 1", cidade="Campinas", uf="SP", **extras)


def test_sem_coordenada_vai_para_nao_atendidos_e_nao_muda_as_rotas():
    normal = gerar_rotas(dados([local("A", 0.1), local("B", 0.2)], {"A": 10, "B": 20}))
    # Mesmo com distâncias informadas e prioridade alta
    d = dados(
        [local("A", 0.1), local("B", 0.2), sem_coordenada("X", prioridade=9)],
        {"A": 10, "B": 20, "X": 40},
        distancias=[Distancia("CD", "X", 1), Distancia("X", "A", 1), Distancia("X", "B", 1)],
    )
    plano = gerar_rotas(d)
    assert plano.rotas == normal.rotas
    assert [(n.local, n.volume, n.motivo) for n in plano.nao_atendidos] == [("X", 40, SEM_COORDENADA)]
    assert SEM_COORDENADA == "sem coordenada: endereço ainda não geocodificado"


def test_dia_so_com_locais_sem_coordenada():
    dia = date(2026, 1, 1)
    plano = gerar_rotas(dados([sem_coordenada("X")], {"X": 40}, dia=dia))
    assert plano.rotas == ()
    assert [(n.data, n.local) for n in plano.nao_atendidos] == [(dia, "X")]


@pytest.mark.parametrize("origem", [None, "CD"])
def test_ponto_de_partida_sem_coordenada(origem):
    d = replace(dados([local("A", 0.1)], {"A": 1}), locais=(sem_coordenada("CD"), local("A", 0.1)))
    with pytest.raises(ErroPlanejamento, match="ponto de partida 'CD' está sem coordenada"):
        gerar_rotas(d, Parametros(origem=origem))


@pytest.mark.parametrize("distancias", [(), (Distancia("CD", "X", 5),)])
def test_conferencia_recusa_visita_a_local_sem_coordenada(distancias):
    d = dados([sem_coordenada("X")], {"X": 40}, [VAN], distancias)
    plano = Plano("CD", (Rota(None, "VAN", 100, (Parada("X", 40),), 10, 60),), ())
    assert conferir_plano(plano, d, Parametros()) == ["rota 1: visita X, que está sem coordenada"]


def test_conferencia_recusa_partida_sem_coordenada():
    d = replace(dados([], {"A": 40}, [VAN]), locais=(sem_coordenada("CD"), local("A", 0.1)))
    plano = Plano("CD", (Rota(None, "VAN", 100, (Parada("A", 40),), 10, 60),), ())
    assert conferir_plano(plano, d, Parametros()) == ["rota 1: visita CD, que está sem coordenada"]
