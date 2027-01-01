from pathlib import Path

from roteirizador.cli import main

EXEMPLO = Path(__file__).parents[1] / "exemplos" / "distribuidora-ficticia"


def test_argumento(capsys):
    assert main(["validar", "--dados", str(EXEMPLO)]) == 0
    assert "Dados válidos: 12 locais" in capsys.readouterr().out


def test_variavel_de_ambiente(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ROTEIRIZADOR_DADOS", str(EXEMPLO))
    assert main(["validar"]) == 0


def test_pasta_padrao_ausente(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ROTEIRIZADOR_DADOS", raising=False)
    assert main(["validar"]) == 2
    assert "dados" in capsys.readouterr().err


def test_dados_com_erro(tmp_path, capsys):
    (tmp_path / "locais.csv").write_text("id;nome\nA;B\n", encoding="utf-8")
    assert main(["validar", "--dados", str(tmp_path)]) == 1
    assert "[ERRO] locais, linha 2, endereco: obrigatório para local sem coordenada" in capsys.readouterr().out


def test_gerar_so_na_tela(capsys, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    assert main(["gerar", "--dados", str(EXEMPLO), "--so-tela"]) == 0
    assert list(tmp_path.iterdir()) == []
    saida = capsys.readouterr().out
    assert "15/01/2026" in saida
    assert "volume 2425 roteirizado e 40 não atendido" in saida


def test_gerar_com_origem_errada(capsys):
    assert main(["gerar", "--dados", str(EXEMPLO), "--origem", "X"]) == 2
    assert "não existe em locais" in capsys.readouterr().err


def test_gerar_grava_em_pasta_nova_a_cada_vez(tmp_path, capsys):
    comando = ["gerar", "--dados", str(EXEMPLO), "--saida", str(tmp_path / "s")]
    assert main(comando) == 0
    assert main(comando) == 0
    pastas = list((tmp_path / "s").iterdir())
    assert len(pastas) == 2
    for pasta in pastas:
        assert (pasta / "rotas.xlsx").is_file()
        assert len(list((pasta / "csv").glob("*.csv"))) == 5


def test_saida_impossivel(tmp_path, capsys):
    (tmp_path / "ocupado").write_text("sou um arquivo")
    assert main(["gerar", "--dados", str(EXEMPLO), "--saida", str(tmp_path / "ocupado")]) == 2
    assert "gravar" in capsys.readouterr().err


def test_gerar_com_partida_sem_coordenada(tmp_path, capsys):
    (tmp_path / "locais.csv").write_text(
        "id;nome;latitude;longitude;endereco;cidade;uf\n"
        "CD;Base;;;Rua Inventada, 1;Campinas;SP\nA;A;-22,9;-47,0;;;\n",
        encoding="utf-8",
    )
    (tmp_path / "demandas.csv").write_text("local;volume\nA;10\n", encoding="utf-8")
    (tmp_path / "veiculos.csv").write_text("tipo;capacidade\nVAN;100\n", encoding="utf-8")
    assert main(["gerar", "--dados", str(tmp_path), "--so-tela"]) == 2
    assert "ponto de partida 'CD' está sem coordenada" in capsys.readouterr().err
