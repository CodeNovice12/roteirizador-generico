from __future__ import annotations

import tomllib
from pathlib import Path

from roteirizador.aplicacao.cenarios import Cenario, ErroCenario, interpretar_cenario
from roteirizador.aplicacao.texto import normalizar_nome


def ler_cenarios(pasta: str | Path) -> tuple[Cenario, ...]:
    """Um cenário por arquivo .toml, em ordem alfabética do nome do arquivo."""
    pasta = Path(pasta).expanduser()
    if not pasta.is_dir():
        raise ErroCenario(f"pasta de cenários não encontrada: {pasta}")
    arquivos = sorted(
        (p for p in pasta.iterdir() if p.suffix.lower() == ".toml"), key=lambda p: p.name.lower()
    )
    if not arquivos:
        raise ErroCenario(f"nenhum arquivo .toml em {pasta}")

    cenarios: dict[str, Cenario] = {}
    for arquivo in arquivos:
        id = normalizar_nome(arquivo.stem)  # também vira nome de pasta no resultado
        if not id or id in cenarios:
            raise ErroCenario(f"{arquivo.name}: nome de arquivo vazio ou parecido demais com outro")
        try:
            conteudo = tomllib.loads(arquivo.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as erro:
            raise ErroCenario(f"não consegui ler {arquivo.name}: {erro}") from erro
        cenarios[id] = interpretar_cenario(id, conteudo)
    return tuple(cenarios.values())
