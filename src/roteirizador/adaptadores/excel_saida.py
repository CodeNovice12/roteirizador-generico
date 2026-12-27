from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from roteirizador.portas.saida import ErroSaida, Formato, TabelaSaida

FORMATOS = {
    Formato.DATA: "dd/mm/yyyy",
    Formato.INTEIRO: "0",
    Formato.DECIMAL: "#,##0.00",
    Formato.PERCENTUAL: "0%",
}
FUNDO = PatternFill("solid", fgColor="1F3A5F")
LARGURA_MAXIMA = 60


class SaidaExcel:
    """Um arquivo .xlsx com uma aba por tabela, montado do zero."""

    def __init__(self, nome: str = "rotas.xlsx") -> None:
        self._nome = nome

    def gravar(self, tabelas: tuple[TabelaSaida, ...], pasta: Path) -> Path:
        livro = Workbook()
        livro.remove(livro.active)
        for tabela in tabelas:
            self._preencher(livro.create_sheet(tabela.nome), tabela)
        caminho = pasta / self._nome
        try:
            with caminho.open("xb") as arquivo:  # "x" = nunca sobrescreve
                livro.save(arquivo)
        except OSError as erro:
            raise ErroSaida(f"não consegui gravar {caminho}: {erro}") from erro
        return caminho

    @staticmethod
    def _preencher(aba, tabela: TabelaSaida) -> None:
        for c, coluna in enumerate(tabela.colunas, start=1):
            celula = aba.cell(1, c, coluna.titulo)
            celula.font = Font(bold=True, color="FFFFFF")
            celula.fill = FUNDO
            celula.alignment = Alignment(horizontal="center", vertical="center")

        for n, linha in enumerate(tabela.linhas, start=2):
            for c, (coluna, valor) in enumerate(zip(tabela.colunas, linha), start=1):
                celula = aba.cell(n, c)
                if isinstance(valor, str):
                    celula.value = ILLEGAL_CHARACTERS_RE.sub("", valor)
                    celula.data_type = "s"  # texto começando com "=" não vira fórmula
                else:
                    celula.value = valor
                if coluna.formato in FORMATOS:
                    celula.number_format = FORMATOS[coluna.formato]
                else:
                    celula.alignment = Alignment(indent=1)  # não cola no número ao lado
                if tabela.tem_total and n == len(tabela.linhas) + 1:
                    celula.font = Font(bold=True)

        for c, coluna in enumerate(tabela.colunas, start=1):
            textos = [coluna.titulo, *(str(lin[c - 1]) for lin in tabela.linhas if isinstance(lin[c - 1], str))]
            largura = min(LARGURA_MAXIMA, max(12, *(len(t) + 4 for t in textos)))
            aba.column_dimensions[get_column_letter(c)].width = largura
        aba.freeze_panes = "A2"
        # O filtro não inclui a linha de total
        ultima = 1 + len(tabela.linhas) - (1 if tabela.tem_total else 0)
        aba.auto_filter.ref = f"A1:{get_column_letter(len(tabela.colunas))}{max(1, ultima)}"
        aba.page_setup.orientation = "landscape"
        aba.page_setup.fitToHeight = 0
        aba.sheet_properties.pageSetUpPr.fitToPage = True
        aba.print_title_rows = "1:1"
