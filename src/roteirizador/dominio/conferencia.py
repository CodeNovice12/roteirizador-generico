"""Confere um plano pronto contra os dados, sem reaproveitar a lógica que o gerou."""

from __future__ import annotations

from collections import Counter, defaultdict

from roteirizador.dominio.distancias import MapaDistancias
from roteirizador.dominio.modelos import DadosEntrada
from roteirizador.dominio.plano import Parametros, Plano

TOLERANCIA = 1e-3


def conferir_plano(plano: Plano, dados: DadosEntrada, parametros: Parametros) -> list[str]:
    """Lista as violações encontradas. Vazia = plano correto."""
    falhas: list[str] = []
    locais = {loc.id: loc for loc in dados.locais}
    veiculos = {v.tipo: v for v in dados.veiculos}
    mapa = MapaDistancias(dados.locais, dados.distancias, parametros.fator_estrada)

    saldo: dict[tuple, float] = defaultdict(float)
    for d in dados.demandas:
        saldo[d.data, d.local] += d.volume
    for rota in plano.rotas:
        for p in rota.paradas:
            saldo[rota.data, p.local] -= p.volume
    for n in plano.nao_atendidos:
        saldo[n.data, n.local] -= n.volume
        if not n.motivo:
            falhas.append(f"{n.local}: não atendido sem motivo")
    for (data, local), diferenca in saldo.items():
        if abs(diferenca) > TOLERANCIA:
            falhas.append(f"{local} em {data}: volume não fecha por {diferenca:g}")

    usados = Counter((r.data, r.veiculo) for r in plano.rotas)
    for (data, tipo), total in usados.items():
        limite = veiculos[tipo].quantidade
        if limite is not None and total > limite:
            falhas.append(f"{tipo} em {data}: {total} rotas para {limite} veículo(s)")

    for i, rota in enumerate(plano.rotas, start=1):
        veiculo = veiculos[rota.veiculo]
        visitados = [locais[p.local] for p in rota.paradas]
        if not visitados or any(p.volume <= 0 for p in rota.paradas):
            falhas.append(f"rota {i}: parada vazia")
        if rota.volume > veiculo.capacidade + TOLERANCIA:
            falhas.append(f"rota {i}: acima da capacidade")
        if len(visitados) > parametros.max_paradas:
            falhas.append(f"rota {i}: paradas demais")
        if len({loc.id for loc in visitados}) != len(visitados):
            falhas.append(f"rota {i}: local repetido")
        if len(visitados) > 1 and any(loc.atendimento_exclusivo for loc in visitados):
            falhas.append(f"rota {i}: atendimento exclusivo dividido")
        if not parametros.misturar_regioes and len({loc.regiao for loc in visitados}) > 1:
            falhas.append(f"rota {i}: regiões misturadas")
        for loc in visitados:
            maximo = veiculos[loc.veiculo_maximo].capacidade if loc.veiculo_maximo else None
            if maximo is not None and veiculo.capacidade > maximo:
                falhas.append(f"rota {i}: {rota.veiculo} não é aceito em {loc.id}")

        pontos = [plano.origem, *(loc.id for loc in visitados), plano.origem]
        sem_coordenada = [id for id in dict.fromkeys(pontos) if not locais[id].tem_coordenada]
        if sem_coordenada:
            falhas.extend(f"rota {i}: visita {id}, que está sem coordenada" for id in sem_coordenada)
            continue  # sem posição não há km para conferir
        trechos = [mapa.km(a, b) for a, b in zip(pontos, pontos[1:])]
        raio = parametros.raio_entre_locais_km
        if raio is not None and any(km > raio + TOLERANCIA for km in trechos[1:-1]):
            falhas.append(f"rota {i}: trecho acima do raio")
        if abs(sum(trechos) - rota.km) > TOLERANCIA:
            falhas.append(f"rota {i}: km não fecha com ida e volta")
        custo = veiculo.custo_fixo + veiculo.custo_km * sum(trechos)
        if abs(custo - rota.custo) > TOLERANCIA:
            falhas.append(f"rota {i}: custo não fecha")
    return falhas
