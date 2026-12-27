import csv
from datetime import date, datetime

import pytest
from openpyxl import load_workbook

from roteirizador.adaptadores.csv_saida import SaidaCsv
from roteirizador.adaptadores.excel_saida import SaidaExcel
from roteirizador.adaptadores.pasta_saida import criar_pasta_saida
from roteirizador.aplicacao.gerar_rotas import gerar_rotas
from roteirizador.aplicacao.relatorio import montar_relatorio
from roteirizador.dominio.modelos import DadosEntrada, Demanda, Local, Veiculo
from roteirizador.dominio.plano import Parametros, Plano
from roteirizador.portas.saida import ErroSaida

DIA = date(2026, 1, 15)
DADOS = DadosEntrada(
    locais=(
        Local("CD", "Base", -22.9, -47.0),
        Local("A", "=1+1", -22.8, -47.0, "Norte"),
        Local("B", "Padaria São João", -22.7, -47.0),
    ),
    demandas=(Demanda("A", 100, DIA), Demanda("B", 90.5, DIA)),
    veiculos=(Veiculo("VAN", 100, 1, 50, 2),),
)
P = Parametros()


def relatorio(plano=None):
    tabelas = montar_relatorio(plano or gerar_rotas(DADOS, P), DADOS, P)
    return {t.nome: t for t in tabelas}


def como_dicts(tabela):
    titulos = [c.titulo for c in tabela.colunas]
    return [dict(zip(titulos, linha, strict=True)) for linha in tabela.linhas]


def test_abas_e_ordem():
    assert list(relatorio()) == ["Resumo", "Rotas", "Paradas", "Não atendidos", "Validação"]


def test_tabelas_fecham_entre_si():
    r = relatorio()
    rota = como_dicts(r["Rotas"])[0]
    paradas = como_dicts(r["Paradas"])
    total = como_dicts(r["Resumo"])[-1]
    assert sum(p["Volume"] for p in paradas) == rota["Volume"] == total["Volume roteirizado"]
    trechos = sum(p["Km desde a anterior"] for p in paradas)
    assert trechos + rota["Km da volta"] == pytest.approx(rota["Km total"])
    assert rota["Custo"] == pytest.approx(50 + 2 * rota["Km total"]) == total["Custo"]
    falta = como_dicts(r["Não atendidos"])[0]
    assert falta["Volume"] == total["Volume não atendido"]
    assert falta["Motivo"]


def test_validacao_acusa_local_que_sumiu():
    assert {v["Situação"] for v in como_dicts(relatorio()["Validação"])} == {"OK"}
    completo = gerar_rotas(DADOS, P)
    furado = Plano(completo.origem, completo.rotas, ())
    ruins = [v["Local"] for v in como_dicts(relatorio(furado)["Validação"]) if v["Situação"] == "ERRO"]
    assert len(ruins) == 2 and "Total" in ruins


def test_excel_reabre_com_tipos_certos(tmp_path):
    tabelas = tuple(relatorio().values())
    livro = load_workbook(SaidaExcel().gravar(tabelas, tmp_path))
    assert livro.sheetnames == [t.nome for t in tabelas]
    for tabela in tabelas:
        aba = livro[tabela.nome]
        assert aba.max_row == len(tabela.linhas) + 1
        for linha, esperada in zip(aba.iter_rows(min_row=2), tabela.linhas):
            for celula, valor in zip(linha, esperada):
                lido = celula.value.date() if isinstance(celula.value, datetime) else celula.value
                assert lido == (pytest.approx(valor) if isinstance(valor, float) else valor)
                assert celula.data_type != "f"  # nada vira fórmula


def test_csv_em_portugues(tmp_path):
    destino = SaidaCsv().gravar(tuple(relatorio().values()), tmp_path)
    assert (destino / "rotas.csv").read_bytes().startswith(b"\xef\xbb\xbf")
    with (destino / "validacao.csv").open(encoding="utf-8-sig", newline="") as f:
        linhas = list(csv.DictReader(f, delimiter=";"))
    assert linhas[1]["Volume pedido"] == "90,50"
    assert linhas[0]["Data"] == "15/01/2026"
    assert linhas[0]["Diferença"] == "0,00"
    textos = "".join(p.read_text(encoding="utf-8-sig") for p in destino.iterdir())
    assert ";=1+1" not in textos and ";'=1+1" in textos


def test_nunca_sobrescreve(tmp_path):
    momento = datetime(2026, 1, 15, 8, 30, 5)
    primeira = criar_pasta_saida(tmp_path, momento)
    segunda = criar_pasta_saida(tmp_path, momento)
    assert (primeira.name, segunda.name) == ("2026-01-15_083005", "2026-01-15_083005_2")
    tabelas = tuple(relatorio().values())
    for saida in (SaidaExcel(), SaidaCsv()):
        saida.gravar(tabelas, primeira)
        with pytest.raises(ErroSaida):
            saida.gravar(tabelas, primeira)
