from datetime import date

import pytest

from roteirizador.adaptadores.memoria import FonteMemoria
from roteirizador.aplicacao.carregar_dados import carregar_dados


def base(**trocas):
    tabelas = {
        "locais": [
            {"id": "CD", "nome": "Base", "latitude": "-22,9", "longitude": "-47,0"},
            {"id": "a1", "nome": "A", "latitude": "-22.8", "longitude": "-47.1", "veiculo_maximo": "van"},
        ],
        "demandas": [{"local": "A1", "volume": "10", "data": "15/01/2026"}],
        "veiculos": [{"tipo": "VAN", "capacidade": "100"}, {"tipo": "TRUCK", "capacidade": "500"}],
    }
    tabelas.update(trocas)
    return carregar_dados(FonteMemoria(tabelas))


def mensagens(problemas):
    return " | ".join(f"{p.tabela}:{p.linha}:{p.campo}:{p.mensagem}" for p in problemas)


def test_dados_validos_viram_modelos():
    r = base()
    assert r.erros == ()
    local = r.dados.locais[1]
    assert (local.id, local.latitude, local.veiculo_maximo) == ("A1", -22.8, "VAN")
    assert (local.prioridade, local.atendimento_exclusivo) == (0, False)
    assert r.dados.demandas[0].data == date(2026, 1, 15)
    assert r.dados.veiculos[0].quantidade is None


@pytest.mark.parametrize("tabela", ["locais", "demandas", "veiculos"])
def test_tabela_obrigatoria_vazia(tabela):
    r = base(**{tabela: []})
    assert r.dados is None
    assert any(p.tabela == tabela for p in r.erros)


def test_tabela_obrigatoria_ausente():
    r = carregar_dados(FonteMemoria({}))
    assert {p.tabela for p in r.erros} == {"locais", "demandas", "veiculos"}


def test_erro_informa_linha_e_campo():
    r = base(demandas=[{"local": "A1", "volume": "10"}, {"local": "A1", "volume": "abc"}])
    assert [(p.linha, p.campo) for p in r.erros] == [(2, "volume")]


def test_junta_todos_os_erros_de_uma_vez():
    r = base(demandas=[{"local": "", "volume": "-1"}, {"local": "XX", "volume": "1"}])
    assert len(r.erros) == 3


def test_referencias_desconhecidas():
    r = base(
        demandas=[{"local": "ZZ", "volume": 1}],
        fretes=[{"local": "A1", "veiculo": "BALSA", "valor": 1}],
    )
    texto = mensagens(r.erros)
    assert "'ZZ' não existe em locais" in texto
    assert "'BALSA' não existe em veiculos" in texto


def test_local_com_erro_nao_gera_erro_em_cascata():
    r = base(locais=[{"id": "A1", "nome": "A", "latitude": "999", "longitude": "0"}])
    assert [p.campo for p in r.erros] == ["latitude"]


def test_id_duplicado():
    r = base(veiculos=[{"tipo": "van", "capacidade": 1}, {"tipo": "VAN", "capacidade": 2}])
    assert "já aparece na linha 1" in mensagens(r.erros)


def test_mais_de_uma_demanda_para_o_mesmo_local_e_permitida():
    r = base(demandas=[{"local": "A1", "volume": 1}, {"local": "A1", "volume": 2}])
    assert len(r.dados.demandas) == 2


def test_apelidos_acentos_e_coluna_desconhecida():
    r = base(veiculos=[{"Veículo": "VAN", "CAPACIDADE": 100, "cor": "azul"}])
    assert r.erros == ()
    assert "coluna 'cor' desconhecida" in mensagens(r.avisos)


def test_volume_acima_do_veiculo_permitido_avisa():
    r = base(demandas=[{"local": "A1", "volume": 150}])  # A1 só aceita VAN (100)
    assert r.dados is not None
    assert "não cabe em uma viagem" in mensagens(r.avisos)


def test_so_volume_zero_e_erro():
    assert base(demandas=[{"local": "A1", "volume": 0}]).dados is None


def test_milhar_ambiguo_avisa():
    r = base(demandas=[{"local": "A1", "volume": "1.234"}])
    assert "ponto decimal" in mensagens(r.avisos)


def test_sem_distancias_avisa_linha_reta():
    assert "linha reta" in mensagens(base().avisos)
    r = base(distancias=[{"origem": "CD", "destino": "A1", "km": 3}])
    assert "linha reta" not in mensagens(r.avisos)
