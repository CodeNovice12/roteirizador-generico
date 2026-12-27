from __future__ import annotations

import math
from collections.abc import Iterable

from roteirizador.dominio.modelos import Distancia, Local

RAIO_TERRA_KM = 6371.0


def linha_reta_km(a: Local, b: Local) -> float:
    lat_a, lat_b = math.radians(a.latitude), math.radians(b.latitude)
    meia_lat = (lat_b - lat_a) / 2
    meia_lon = math.radians(b.longitude - a.longitude) / 2
    h = math.sin(meia_lat) ** 2 + math.cos(lat_a) * math.cos(lat_b) * math.sin(meia_lon) ** 2
    return 2 * RAIO_TERRA_KM * math.asin(math.sqrt(min(1.0, h)))


class MapaDistancias:
    """Distância informada; senão a do sentido contrário; senão linha reta x fator."""

    def __init__(
        self, locais: Iterable[Local], informadas: Iterable[Distancia], fator_estrada: float
    ) -> None:
        self._locais = {loc.id: loc for loc in locais}
        self._km = {(d.origem, d.destino): d.km for d in informadas}
        self._fator = fator_estrada
        self._cache: dict[tuple[str, str], float] = {}

    def km(self, origem: str, destino: str) -> float:
        if origem == destino:
            return 0.0
        par = (origem, destino)
        if par not in self._cache:
            km = self._km.get(par, self._km.get((destino, origem)))
            if km is None:
                km = linha_reta_km(self._locais[origem], self._locais[destino]) * self._fator
            self._cache[par] = km
        return self._cache[par]
