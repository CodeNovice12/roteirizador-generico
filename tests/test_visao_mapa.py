from datetime import date

import pytest

from roteirizador.aplicacao.gerar_rotas import FROTA_ESGOTADA, SEM_COORDENADA, gerar_rotas
from roteirizador.aplicacao.visao_mapa import montar_visao
from roteirizador.dominio.modelos import DadosEntrada, Demanda, Local, Veiculo
from roteirizador.dominio.plano import NaoAtendido, Parada, Plano, Rota

DIA = date(2026, 1, 15)
LOCAIS = (
    Local("CD", "Base", -22.9, -47.0),
    Local("A", "Mercado", -22.8, -47.1),
    Local("B", "Padaria", -22.7, -47.2),
    Local("C", "Só endereço", endereco="Rua X, 1", cidade="Campinas", uf="SP"),
)
DADOS = DadosEntrada(LOCAIS, (Demanda("A", 1),), (Veiculo("VAN", 100),))


def rota(*paradas, veiculo="VAN", km=10.0, custo=50.0):
    return Rota(DIA, veiculo, 100, tuple(Parada(*p) for p in paradas), km, custo)


def visao(rotas=(), faltas=()):
    return montar_visao(Plano("CD", tuple(rotas), tuple(faltas)), DADOS)


def test_trajeto_sai_do_cd_segue_a_ordem_e_volta():
    r = visao([rota(("B", 30), ("A", 20))]).rotas[0]
    assert r.trajeto == ((-22.9, -47.0), (-22.7, -47.2), (-22.8, -47.1), (-22.9, -47.0))
    assert [(p.ordem, p.local, p.nome, p.volume) for p in r.paradas] == [
        (1, "B", "Padaria", 30),
        (2, "A", "Mercado", 20),
    ]


def test_rota_tem_o_mesmo_codigo_do_excel_e_os_valores_do_plano():
    v = visao([rota(("A", 20)), rota(("B", 50), veiculo="TRUCK", km=12.5, custo=99)])
    assert [r.codigo for r in v.rotas] == ["R01", "R02"]
    r = v.rotas[1]
    assert (r.data, r.veiculo, r.km, r.custo, r.ocupacao) == (DIA, "TRUCK", 12.5, 99, 0.5)


def test_cd_destacado():
    cd = visao().origem
    assert (cd.local, cd.nome, cd.latitude, cd.longitude) == ("CD", "Base", -22.9, -47.0)


def test_nao_atendido_com_posicao_vai_para_o_mapa_e_sem_posicao_fica_separado():
    v = visao(faltas=[
        NaoAtendido(DIA, "A", 90, FROTA_ESGOTADA),
        NaoAtendido(DIA, "C", 40, SEM_COORDENADA),
    ])
    assert [(n.local, n.posicao, n.motivo) for n in v.nao_atendidos_no_mapa] == [
        ("A", (-22.8, -47.1), FROTA_ESGOTADA)
    ]
    assert [(n.local, n.nome, n.volume) for n in v.nao_atendidos_sem_posicao] == [
        ("C", "Só endereço", 40)
    ]


@pytest.mark.parametrize(("rotas", "parcial"), [([rota(("A", 10))], True), ([], False)])
def test_indica_quando_o_local_foi_atendido_so_em_parte(rotas, parcial):
    v = visao(rotas, [NaoAtendido(DIA, "A", 90, FROTA_ESGOTADA)])
    assert v.nao_atendidos[0].atendido_em_parte is parcial


def test_entrega_em_outro_dia_nao_conta_como_parcial():
    v = visao([rota(("A", 10))], [NaoAtendido(date(2026, 1, 16), "A", 90, FROTA_ESGOTADA)])
    assert v.nao_atendidos[0].atendido_em_parte is False


def test_resumo_soma_o_plano():
    v = visao([rota(("A", 20)), rota(("B", 50))], [NaoAtendido(DIA, "C", 40, SEM_COORDENADA)])
    s = v.resumo
    assert (s.rotas, s.km, s.custo, s.volume_roteirizado, s.volume_nao_atendido, s.ocupacao) == (
        2, 20, 100, 70, 40, 0.35
    )


def test_resumo_sem_rotas_nao_divide_por_zero():
    assert visao().resumo.ocupacao == 0


def test_limites_incluem_cd_paradas_e_nao_atendidos():
    v = visao([rota(("A", 20))], [NaoAtendido(DIA, "B", 5, FROTA_ESGOTADA)])
    assert v.limites == ((-22.9, -47.2), (-22.7, -47.0))


def test_mostra_o_plano_gerado_pelo_motor():
    dados = DadosEntrada(LOCAIS, (Demanda("A", 60), Demanda("B", 60), Demanda("C", 5)),
                         (Veiculo("VAN", 100, None, 10, 1),))
    plano = gerar_rotas(dados)
    v = montar_visao(plano, dados)
    assert v.resumo.km == pytest.approx(plano.km)
    assert {p.local for r in v.rotas for p in r.paradas} == {"A", "B"}
    assert [n.local for n in v.nao_atendidos_sem_posicao] == ["C"]
