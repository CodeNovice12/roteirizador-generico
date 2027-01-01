from pathlib import Path

import pytest
from openpyxl import load_workbook

from roteirizador.adaptadores.cenarios_toml import ler_cenarios
from roteirizador.adaptadores.fabrica import abrir_fonte
from roteirizador.aplicacao.carregar_dados import carregar_dados
from roteirizador.aplicacao.cenarios import (
    Cenario,
    ErroCenario,
    comparar_cenarios,
    interpretar_cenario,
    melhor_cenario,
)
from roteirizador.aplicacao.gerar_rotas import SEM_COORDENADA
from roteirizador.aplicacao.relatorio_cenarios import montar_comparacao
from roteirizador.cli import main
from roteirizador.dominio.conferencia import conferir_plano
from roteirizador.dominio.plano import Parametros

EXEMPLOS = Path(__file__).parents[1] / "exemplos"
DADOS = carregar_dados(abrir_fonte(EXEMPLOS / "distribuidora-ficticia")).dados


@pytest.fixture(scope="module")
def exemplo():
    return comparar_cenarios(DADOS, ler_cenarios(EXEMPLOS / "cenarios"))


def test_exemplos_mostram_diferencas_reais(exemplo):
    separadas = exemplo[2]
    assert [r.cenario.nome for r in exemplo] == ["Base", "Frota reduzida", "Regiões separadas"]
    assert [r.plano.volume_nao_atendido for r in exemplo] == [40, 130, 40]
    assert [(len(r.plano.rotas), round(r.plano.custo, 2)) for r in exemplo] == [
        (6, 2454.97), (7, 2344.13), (7, 2518.57),
    ]
    for r in exemplo:
        assert ("L011", SEM_COORDENADA) in [(n.local, n.motivo) for n in r.plano.nao_atendidos]
    regiao = {loc.id: loc.regiao for loc in DADOS.locais}
    for rota in separadas.plano.rotas:
        assert len({regiao[p.local] for p in rota.paradas}) == 1
    for r in exemplo:
        assert conferir_plano(r.plano, r.dados, r.cenario.parametros) == []


def test_cenario_nao_altera_os_dados_originais(exemplo):
    assert {v.tipo: v.quantidade for v in DADOS.veiculos} == {"VUC": 4, "TOCO": 3, "TRUCK": 2}
    assert {v.tipo: v.quantidade for v in exemplo[1].dados.veiculos} == {
        "VUC": 4, "TOCO": 2, "TRUCK": 1,
    }


def test_mais_barato_que_deixa_entrega_para_tras_nao_vence():
    parado = Cenario("p", "Quase parado", frota={"TRUCK": 0, "TOCO": 0, "VUC": 1})
    base, barato = resultados = comparar_cenarios(DADOS, [Cenario("b", "Base"), parado])
    assert barato.plano.custo < base.plano.custo
    assert melhor_cenario(resultados) is base


def test_tabela_de_comparacao(exemplo):
    comparacao, frota, faltas, configuracao = montar_comparacao(exemplo)
    linhas = [dict(zip([c.titulo for c in comparacao.colunas], lin)) for lin in comparacao.linhas]
    assert linhas[0]["Custo x referência"] == 0
    for linha, r in zip(linhas, exemplo):
        assert linha["Custo"] - linha["Custo x referência"] == pytest.approx(exemplo[0].plano.custo)
        assert linha["Volume não atendido"] == r.plano.volume_nao_atendido
    assert [lin["Destaque"] for lin in linhas].count("Melhor") == 1
    assert len(frota.linhas) == 9
    assert len(faltas.linhas) == sum(len(r.plano.nao_atendidos) for r in exemplo)
    assert len(configuracao.linhas) == 3


def test_interpreta_todas_as_opcoes():
    c = interpretar_cenario(
        "x",
        {
            "rotas": {"max_paradas": 4, "raio_entre_locais_km": 12, "separar_regioes": True,
                      "fator_estrada": 1.5, "origem": "CD01", "tentativas": 2},
            "frota": {"vuc": "ilimitada", "TOCO": 0},
        },
    )
    assert c.nome == "x"
    assert c.parametros == Parametros("CD01", 4, 12, False, 1.5, 2)
    assert c.frota == {"VUC": None, "TOCO": 0}


@pytest.mark.parametrize(
    "conteudo, trecho",
    [
        ({"max_paradas": 3}, "'max_paradas' desconhecida"),
        ({"rotas": {"max_parada": 3}}, "'rotas.max_parada' desconhecida"),
        ({"rotas": {"max_paradas": True}}, "número inteiro"),
        ({"rotas": {"max_paradas": 0}}, "pelo menos 1"),
        ({"rotas": {"separar_regioes": "sim"}}, "true ou false"),
        ({"rotas": {"raio_entre_locais_km": float("nan")}}, "um número"),
        ({"rotas": 5}, r"seção \[rotas\]"),
        ({"frota": {"VUC": -1}}, "a partir de 0"),
        ({"frota": {"VUC": 1, "vuc": 2}}, "repetido"),
        ({"nome": ""}, "texto"),
    ],
)
def test_configuracao_invalida(conteudo, trecho):
    with pytest.raises(ErroCenario, match=trecho):
        interpretar_cenario("x", conteudo)


def test_erros_da_comparacao():
    with pytest.raises(ErroCenario, match="'BALSA' não existe"):
        comparar_cenarios(DADOS, [Cenario("x", "X", frota={"BALSA": 1})])
    with pytest.raises(ErroCenario, match="mais de um cenário"):
        comparar_cenarios(DADOS, [Cenario("a", "Igual"), Cenario("b", "igual")])
    with pytest.raises(ErroCenario, match="cenário 'x': a origem"):
        comparar_cenarios(DADOS, [Cenario("x", "X", parametros=Parametros(origem="ZZ"))])


def test_erros_de_arquivo(tmp_path):
    with pytest.raises(ErroCenario, match="não encontrada"):
        ler_cenarios(tmp_path / "nada")
    with pytest.raises(ErroCenario, match="nenhum arquivo"):
        ler_cenarios(tmp_path)
    (tmp_path / "a.toml").write_text("nome = ")
    with pytest.raises(ErroCenario, match="a.toml"):
        ler_cenarios(tmp_path)


def test_aceita_arquivo_salvo_com_bom(tmp_path):
    (tmp_path / "a.toml").write_text('nome = "Ação"', encoding="utf-8-sig")
    assert ler_cenarios(tmp_path)[0].nome == "Ação"


def test_cli_comparar(tmp_path, capsys):
    comando = ["comparar", "--dados", str(EXEMPLOS / "distribuidora-ficticia")]
    assert main([*comando, "--cenarios", str(EXEMPLOS / "cenarios"), "--saida", str(tmp_path)]) == 0
    assert "Melhor: Base" in capsys.readouterr().out
    pasta = next(tmp_path.iterdir())
    assert sorted(p.name for p in pasta.iterdir()) == [
        "comparacao.xlsx", "csv", "rotas_base.xlsx",
        "rotas_frota_reduzida.xlsx", "rotas_regioes_separadas.xlsx",
    ]
    assert load_workbook(pasta / "comparacao.xlsx").sheetnames == [
        "Comparação", "Frota", "Não atendidos", "Configuração",
    ]
    assert main([*comando, "--cenarios", str(tmp_path / "nada")]) == 2
    assert "comparar" in capsys.readouterr().err
