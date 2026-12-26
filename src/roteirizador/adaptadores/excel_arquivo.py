from __future__ import annotations

from pathlib import Path
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from roteirizador.aplicacao.texto import normalizar_nome
from roteirizador.portas.fonte_dados import ErroFonte, Linha, Tabela


class FonteExcel:
    """Um arquivo .xlsx com uma aba por tabela. Aberto somente para leitura."""

    def __init__(self, arquivo: Path) -> None:
        self._arquivo = arquivo

    def ler(self) -> dict[str, Tabela]:
        try:
            pasta = load_workbook(self._arquivo, read_only=True, data_only=True)
        except (OSError, BadZipFile, InvalidFileException, KeyError, ValueError) as erro:
            raise ErroFonte(f"não consegui abrir {self._arquivo.name}: {erro}") from erro
        try:
            tabelas: dict[str, Tabela] = {}
            for aba in pasta.worksheets:
                nome = normalizar_nome(aba.title)
                if nome in tabelas:
                    raise ErroFonte(f"mais de uma aba para a tabela '{nome}'")
                tabelas[nome] = self._ler_aba(aba)
            return tabelas
        finally:
            pasta.close()

    @staticmethod
    def _ler_aba(aba) -> Tabela:
        linhas_aba = aba.iter_rows(values_only=True)
        cabecalho = next(linhas_aba, ())
        posicoes = [(i, str(c).strip()) for i, c in enumerate(cabecalho) if c not in (None, "")]
        linhas = []
        for numero, celulas in enumerate(linhas_aba, start=2):
            valores = {nome: celulas[i] for i, nome in posicoes if i < len(celulas)}
            if any(v is not None and str(v).strip() for v in valores.values()):
                linhas.append(Linha(numero, valores))
        return Tabela(tuple(nome for _, nome in posicoes), tuple(linhas))
