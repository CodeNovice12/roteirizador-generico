"""Garante que o núcleo não dependa de arquivo, linha de comando ou biblioteca externa."""

import ast
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).parents[1] / "src" / "roteirizador"
PERMITIDO = {
    "dominio": {"dominio"},
    "portas": {"dominio", "portas"},
    "aplicacao": {"dominio", "portas", "aplicacao"},
}


@pytest.mark.parametrize("camada", PERMITIDO)
def test_dependencias_da_camada(camada):
    for arquivo in (RAIZ / camada).glob("*.py"):
        for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8"))):
            if isinstance(no, ast.Import):
                nomes = [a.name for a in no.names]
            elif isinstance(no, ast.ImportFrom):
                nomes = [no.module or ""]
            else:
                continue
            for nome in nomes:
                partes = nome.split(".")
                if partes[0] == "roteirizador":
                    assert partes[1] in PERMITIDO[camada], f"{arquivo.name} importa {nome}"
                else:
                    assert partes[0] in sys.stdlib_module_names, f"{arquivo.name} importa {nome}"
