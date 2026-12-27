from __future__ import annotations

from datetime import datetime
from pathlib import Path

from roteirizador.portas.saida import ErroSaida


def criar_pasta_saida(base: str | Path, momento: datetime) -> Path:
    """Cria uma pasta nova a cada execução, para nunca sobrescrever um resultado."""
    base = Path(base).expanduser()
    nome = f"{momento:%Y-%m-%d_%H%M%S}"
    try:
        base.mkdir(parents=True, exist_ok=True)
        for n in range(1, 1000):
            pasta = base / (nome if n == 1 else f"{nome}_{n}")
            try:
                pasta.mkdir()
                return pasta
            except FileExistsError:
                continue
    except OSError as erro:
        raise ErroSaida(f"não consegui criar a pasta em {base}: {erro}") from erro
    raise ErroSaida(f"há resultados demais em {base} neste mesmo segundo")
