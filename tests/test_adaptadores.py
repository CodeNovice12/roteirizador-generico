from datetime import datetime
from pathlib import Path

import pytest
from openpyxl import Workbook

from roteirizador.adaptadores.fabrica import abrir_fonte
from roteirizador.aplicacao.carregar_dados import carregar_dados
from roteirizador.portas.fonte_dados import ErroFonte

EXEMPLO = Path(__file__).parents[1] / "exemplos" / "distribuidora-ficticia"


def excel_do_exemplo(destino: Path) -> Path:
    """Mesmo conteúdo do exemplo em CSV, com tipos nativos do Excel."""
    pasta = Workbook()
    pasta.remove(pasta.active)
    for nome, tabela in abrir_fonte(EXEMPLO).ler().items():
        aba = pasta.create_sheet(nome.capitalize())
        aba.append(tabela.colunas)
        for linha in tabela.linhas:
            aba.append([nativo(c, linha.valores[c]) for c in tabela.colunas])
    pasta.save(destino)
    return destino


def nativo(coluna, valor):
    if valor == "":
        return None
    if coluna == "data":
        return datetime.fromisoformat(valor)
    if coluna == "cep":
        return int(valor.replace("-", ""))  # o Excel perde o zero inicial
    try:
        return float(valor.replace(",", "."))
    except ValueError:
        return valor


def test_exemplo_e_valido():
    r = carregar_dados(abrir_fonte(EXEMPLO))
    assert r.erros == ()
    assert len(r.dados.locais) == 12
    assert sum(d.volume for d in r.dados.demandas) == 2465


def test_csv_e_excel_dao_o_mesmo_resultado(tmp_path):
    arquivo = excel_do_exemplo(tmp_path / "dados.xlsx")
    antes = arquivo.read_bytes()
    assert carregar_dados(abrir_fonte(arquivo)) == carregar_dados(abrir_fonte(EXEMPLO))
    assert arquivo.read_bytes() == antes  # a entrada nunca é alterada


@pytest.mark.parametrize("codificacao", ["utf-8", "utf-8-sig", "cp1252"])
@pytest.mark.parametrize("separador", [";", ",", "\t"])
def test_csv_codificacoes_e_separadores(tmp_path, codificacao, separador):
    linhas = [["tipo", "capacidade"], ["CAMINHÃO", "10"]]
    texto = "\r\n".join(separador.join(l) for l in linhas)
    (tmp_path / "Veículos.csv").write_bytes(texto.encode(codificacao))
    tabela = abrir_fonte(tmp_path).ler()["veiculos"]
    assert tabela.linhas[0].valores == {"tipo": "CAMINHÃO", "capacidade": "10"}
    assert tabela.linhas[0].numero == 2


def test_virgula_decimal_em_csv_separado_por_virgula(tmp_path):
    (tmp_path / "veiculos.csv").write_text("tipo,capacidade\nVAN,10,5\n", encoding="utf-8")
    with pytest.raises(ErroFonte, match="linha 2"):
        abrir_fonte(tmp_path).ler()


def test_fontes_invalidas(tmp_path):
    with pytest.raises(ErroFonte, match="não encontrado"):
        abrir_fonte(tmp_path / "nada")
    with pytest.raises(ErroFonte, match="nenhum arquivo"):
        abrir_fonte(tmp_path).ler()
    (tmp_path / "a.pdf").write_text("x")
    with pytest.raises(ErroFonte, match="não suportado"):
        abrir_fonte(tmp_path / "a.pdf")
    (tmp_path / "a.xlsx").write_text("não é excel")
    with pytest.raises(ErroFonte, match="a.xlsx"):
        abrir_fonte(tmp_path / "a.xlsx").ler()
