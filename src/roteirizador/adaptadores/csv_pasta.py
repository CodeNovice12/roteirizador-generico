from __future__ import annotations

import csv
import io
from pathlib import Path

from roteirizador.aplicacao.texto import normalizar_nome
from roteirizador.portas.fonte_dados import ErroFonte, Linha, Tabela


class FonteCsv:
    """Uma pasta com um CSV por tabela (locais.csv, demandas.csv...)."""

    def __init__(self, pasta: Path) -> None:
        self._pasta = pasta

    def ler(self) -> dict[str, Tabela]:
        arquivos = sorted(p for p in self._pasta.iterdir() if p.suffix.lower() == ".csv")
        if not arquivos:
            raise ErroFonte(f"nenhum arquivo .csv em {self._pasta}")
        tabelas: dict[str, Tabela] = {}
        for arquivo in arquivos:
            nome = normalizar_nome(arquivo.stem)
            if nome in tabelas:
                raise ErroFonte(f"mais de um arquivo para a tabela '{nome}'")
            tabelas[nome] = self._ler_arquivo(arquivo)
        return tabelas

    def _ler_arquivo(self, arquivo: Path) -> Tabela:
        try:
            conteudo = arquivo.read_bytes()
        except OSError as erro:
            raise ErroFonte(f"não consegui abrir {arquivo.name}: {erro}") from erro
        try:
            texto = conteudo.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = conteudo.decode("cp1252", errors="replace")  # CSV salvo pelo Excel antigo

        cabecalho = texto.split("\n", 1)[0]
        separador = max(";,\t", key=cabecalho.count)
        leitor = csv.reader(io.StringIO(texto, newline=""), delimiter=separador)
        try:
            colunas = tuple(c.strip() for c in next(leitor, []))
            linhas = []
            for celulas in leitor:
                if not any(c.strip() for c in celulas):
                    continue
                if len(celulas) > len(colunas) and any(c.strip() for c in celulas[len(colunas):]):
                    raise ErroFonte(
                        f"{arquivo.name}, linha {leitor.line_num}: há mais valores que colunas. "
                        "Se usar vírgula decimal, separe as colunas com ponto e vírgula"
                    )
                linhas.append(Linha(leitor.line_num, dict(zip(colunas, celulas))))
        except csv.Error as erro:
            raise ErroFonte(f"{arquivo.name}, linha {leitor.line_num}: {erro}") from erro
        return Tabela(colunas, tuple(linhas))
