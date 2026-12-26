from __future__ import annotations

from pathlib import Path

from roteirizador.adaptadores.csv_pasta import FonteCsv
from roteirizador.adaptadores.excel_arquivo import FonteExcel
from roteirizador.portas.fonte_dados import ErroFonte, FonteDados


def abrir_fonte(caminho: str | Path) -> FonteDados:
    """Escolhe o adaptador pelo caminho: pasta = CSV, arquivo .xlsx = Excel."""
    caminho = Path(caminho).expanduser()
    if caminho.is_dir():
        return FonteCsv(caminho)
    if not caminho.exists():
        raise ErroFonte(f"caminho não encontrado: {caminho}")
    if caminho.suffix.lower() in {".xlsx", ".xlsm"}:
        return FonteExcel(caminho)
    raise ErroFonte(f"formato não suportado: {caminho.name} (use uma pasta com CSVs ou um .xlsx)")
