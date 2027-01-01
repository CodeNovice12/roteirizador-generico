"""Abre a tela de demonstração de verdade, sem navegador. Só roda com o extra [demo]."""

from io import BytesIO
from pathlib import Path

import pytest
from openpyxl import load_workbook

pytest.importorskip("streamlit")
pytest.importorskip("folium")

from streamlit.testing.v1 import AppTest  # noqa: E402

RAIZ = Path(__file__).parents[1]


@pytest.fixture
def tela():
    app = AppTest.from_file(str(RAIZ / "demo" / "app.py"), default_timeout=60).run()
    assert not app.exception
    return app


def gerar(app, cenario=None):
    if cenario:
        app.selectbox(key="cenario").select(cenario).run()
    app.button(key="gerar").click().run()
    assert not app.exception
    return app


def numeros(app):
    return {m.label: m.value for m in app.metric}


def test_abre_sem_resultado_e_com_os_exemplos(tela):
    assert tela.selectbox(key="exemplo").options == ["Distribuidora fictícia"]
    assert tela.selectbox(key="cenario").options == ["Base", "Frota reduzida", "Regiões separadas"]
    assert not tela.metric


def test_gerar_mostra_os_mesmos_numeros_da_linha_de_comando(tela):
    n = numeros(gerar(tela))
    assert (n["Rotas"], n["Km"], n["Custo"], n["Volume não atendido"]) == (
        "6", "261,9", "R$ 2.454,97", "40"
    )


def test_local_sem_coordenada_e_avisado_ao_lado_do_mapa(tela):
    assert any("L011" in w.value for w in gerar(tela).warning)


def test_cenario_muda_o_resultado(tela):
    assert numeros(gerar(tela, "Frota reduzida"))["Volume não atendido"] == "130"


def test_trocar_o_cenario_apaga_o_resultado_antigo(tela):
    gerar(tela)
    tela.selectbox(key="cenario").select("Frota reduzida").run()
    assert not tela.metric


def test_excel_baixado_tem_as_abas_do_gerar(tela):
    gerar(tela)
    livro = load_workbook(BytesIO(tela.session_state["resultado"].excel))
    assert livro.sheetnames == ["Resumo", "Rotas", "Paradas", "Não atendidos", "Validação"]


def test_mapa_usa_as_etiquetas_e_nao_o_alfinete_padrao(tela):
    mapa = gerar(tela).session_state["resultado"].mapa
    assert mapa.count("L.marker(") == 12  # 10 locais, L009 em duas rotas, e o CD
    assert mapa.count(".setIcon(") == 12


def test_mapa_marca_quem_ficou_sem_atendimento(tela):
    assert "faltou 90" not in gerar(tela).session_state["resultado"].mapa
    assert "faltou 90" in gerar(tela, "Frota reduzida").session_state["resultado"].mapa
