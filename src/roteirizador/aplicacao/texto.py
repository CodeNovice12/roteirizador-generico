from __future__ import annotations

import re
import unicodedata


def normalizar_nome(valor: object) -> str:
    """'Veículo Máximo' -> 'veiculo_maximo'."""
    texto = unicodedata.normalize("NFKD", str(valor or ""))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "_", texto.lower()).strip("_")
