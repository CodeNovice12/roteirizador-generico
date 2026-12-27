"""Geração das rotas de um dia.

Heurística, não solução ótima: monta as rotas encaixando cada carga onde o custo sobe
menos, melhora trocando paradas de lugar e repete com várias ordens. Fica o melhor plano.
As ordens aleatórias usam semente fixa: a mesma entrada dá sempre o mesmo resultado.
"""

from __future__ import annotations

import math
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from roteirizador.dominio.distancias import MapaDistancias
from roteirizador.dominio.modelos import Local, Veiculo
from roteirizador.dominio.plano import Parametros

FOLGA = 1e-6  # tolerância para somas de decimais

Custo = tuple[float, float]  # (dinheiro, km): km desempata quando não há custos


@dataclass(frozen=True)
class Carga:
    local: str
    volume: float


@dataclass
class RotaDia:
    veiculo: Veiculo
    cargas: list[Carga]
    km: float
    reordenar: bool = True  # mudou desde a última reordenação

    @property
    def volume(self) -> float:
        return sum(c.volume for c in self.cargas)

    @property
    def custo(self) -> Custo:
        return custo_rota(self.veiculo, self.km)


def custo_rota(veiculo: Veiculo, km: float) -> Custo:
    return (veiculo.custo_fixo + veiculo.custo_km * km, km)


def limites_por_local(
    locais: Mapping[str, Local], veiculos: Sequence[Veiculo]
) -> dict[str, float]:
    """Maior capacidade aceita em cada local. Veículos menores também são aceitos."""
    capacidade = {v.tipo: v.capacidade for v in veiculos}
    return {
        loc.id: capacidade[loc.veiculo_maximo] if loc.veiculo_maximo else math.inf
        for loc in locais.values()
    }


class RoteirizadorDia:
    def __init__(
        self,
        origem: str,
        locais: Mapping[str, Local],
        veiculos: Sequence[Veiculo],
        distancias: MapaDistancias,
        parametros: Parametros,
    ) -> None:
        self.origem = origem
        self.locais = locais
        self.veiculos = sorted(veiculos, key=lambda v: (v.capacidade, v.tipo))
        self.limite = limites_por_local(locais, veiculos)
        self.km = distancias.km
        self.maior_capacidade = max(v.capacidade for v in veiculos)
        self.p = parametros

    def planejar(self, cargas: Sequence[Carga]) -> tuple[list[RotaDia], list[Carga]]:
        """Devolve as rotas e o que ficou sem atendimento."""
        melhor = None
        for ordem in self._ordens(cargas):
            tentativa = _Tentativa(self)
            tentativa.montar(ordem)
            nota = tentativa.nota()
            if melhor is None or nota < melhor[0]:
                melhor = (nota, tentativa)
        assert melhor is not None
        return melhor[1].rotas, melhor[1].pendentes

    def _ordens(self, cargas: Sequence[Carga]):
        """Prioridade sempre vem primeiro; o resto varia entre as tentativas."""

        def prioridade(c: Carga) -> int:
            return -self.locais[c.local].prioridade

        criterios = [
            lambda c: (self.limite[c.local], -c.volume, c.local),
            lambda c: (-c.volume, c.local),
            lambda c: (-self.km(self.origem, c.local), c.local),
        ]
        sorteio = random.Random(0)
        base = sorted(cargas, key=lambda c: c.local)
        for i in range(self.p.tentativas):
            if i < len(criterios):
                ordem = sorted(base, key=criterios[i])
            else:
                ordem = base[:]
                sorteio.shuffle(ordem)
            yield sorted(ordem, key=prioridade)

    def km_total(self, cargas: Sequence[Carga]) -> float:
        pontos = [self.origem, *(c.local for c in cargas), self.origem]
        return sum(self.km(a, b) for a, b in zip(pontos, pontos[1:]))

    def trecho_permitido(self, a: str, b: str) -> bool:
        raio = self.p.raio_entre_locais_km
        return raio is None or self.origem in (a, b) or self.km(a, b) <= raio + FOLGA

    def combina(self, carga: Carga, outras: Sequence[Carga]) -> bool:
        """A carga pode dividir a rota com estas outras?"""
        if not outras:
            return True
        if len(outras) >= self.p.max_paradas:
            return False
        if carga.volume + sum(c.volume for c in outras) > self.maior_capacidade + FOLGA:
            return False
        local = self.locais[carga.local]
        for outra in outras:
            vizinho = self.locais[outra.local]
            if vizinho.id == local.id:
                return False
            if local.atendimento_exclusivo or vizinho.atendimento_exclusivo:
                return False
            if not self.p.misturar_regioes and vizinho.regiao != local.regiao:
                return False
        return True


class _Tentativa:
    def __init__(self, r: RoteirizadorDia) -> None:
        self.r = r
        self.rotas: list[RotaDia] = []
        self.pendentes: list[Carga] = []
        self.livres = {
            v.tipo: math.inf if v.quantidade is None else v.quantidade for v in r.veiculos
        }

    def nota(self) -> tuple:
        """Menor é melhor: primeiro atender (por prioridade), depois custo, depois km."""
        falta: dict[int, float] = {}
        for c in self.pendentes:
            nivel = self.r.locais[c.local].prioridade
            falta[nivel] = falta.get(nivel, 0.0) + c.volume
        niveis = sorted({loc.prioridade for loc in self.r.locais.values()}, reverse=True)
        return (
            tuple(round(falta.get(n, 0.0), 6) for n in niveis),
            round(sum(x.custo[0] for x in self.rotas), 6),
            round(sum(x.km for x in self.rotas), 6),
        )

    def montar(self, ordem: Sequence[Carga]) -> None:
        for carga in ordem:
            self._alocar(carga)
        self._melhorar()
        if self.pendentes:
            # A melhoria pode ter liberado veículo
            faltando, self.pendentes = self.pendentes, []
            for carga in faltando:
                self._alocar(carga)
            self._melhorar()

    # --- construção -----------------------------------------------------

    def _alocar(self, carga: Carga) -> None:
        resto = carga.volume
        while resto > FOLGA:
            pedaco = Carga(carga.local, resto)
            if self._encaixar(pedaco):
                return
            # Não coube inteira: enche o maior veículo permitido que ainda está livre
            maior = self._maior_livre(carga.local)
            if maior is None:
                self.pendentes.append(pedaco)
                return
            cheia = Carga(carga.local, min(resto, maior.capacidade))
            self._abrir(maior, cheia)
            resto -= cheia.volume

    def _encaixar(self, carga: Carga) -> bool:
        melhor: tuple[Custo, int, int, Veiculo, float] | None = None
        for i, rota in enumerate(self.rotas):
            if not self.r.combina(carga, rota.cargas):
                continue
            posicao = self._melhor_posicao(rota.cargas, rota.km, carga)
            if posicao is None:
                continue
            onde, km = posicao
            veiculo = self._veiculo_para([*rota.cargas, carga], km, atual=rota.veiculo)
            if veiculo is None:
                continue
            novo, antigo = custo_rota(veiculo, km), rota.custo
            opcao = ((novo[0] - antigo[0], novo[1] - antigo[1]), i, onde, veiculo, km)
            if melhor is None or opcao[0] < melhor[0]:
                melhor = opcao

        km = self.r.km_total([carga])
        veiculo = self._veiculo_para([carga], km)
        if veiculo is not None and (melhor is None or custo_rota(veiculo, km) < melhor[0]):
            self._abrir(veiculo, carga)
            return True
        if melhor is None:
            return False
        _, i, onde, veiculo, km = melhor
        rota = self.rotas[i]
        rota.cargas.insert(onde, carga)
        rota.km = km
        rota.reordenar = True
        self._trocar_veiculo(rota, veiculo)
        return True

    def _melhor_posicao(
        self, cargas: Sequence[Carga], km_atual: float, carga: Carga
    ) -> tuple[int, float] | None:
        r = self.r
        pontos = [r.origem, *(c.local for c in cargas), r.origem]
        melhor = None
        for i, (a, b) in enumerate(zip(pontos, pontos[1:])):
            if not (r.trecho_permitido(a, carga.local) and r.trecho_permitido(carga.local, b)):
                continue
            km = km_atual - r.km(a, b) + r.km(a, carga.local) + r.km(carga.local, b)
            if melhor is None or km < melhor[1]:
                melhor = (i, km)
        return melhor

    def _veiculo_para(
        self, cargas: Sequence[Carga], km: float, atual: Veiculo | None = None
    ) -> Veiculo | None:
        """O mais barato que leva tudo, é aceito em todas as paradas e está livre."""
        volume = sum(c.volume for c in cargas)
        limite = min(self.r.limite[c.local] for c in cargas)
        opcoes = [
            v
            for v in self.r.veiculos
            if volume <= v.capacidade + FOLGA
            and v.capacidade <= limite + FOLGA
            and (self.livres[v.tipo] > 0 or (atual is not None and v.tipo == atual.tipo))
        ]
        return min(opcoes, key=lambda v: custo_rota(v, km), default=None)

    def _maior_livre(self, local: str) -> Veiculo | None:
        limite = self.r.limite[local]
        opcoes = [
            v for v in self.r.veiculos if self.livres[v.tipo] > 0 and v.capacidade <= limite + FOLGA
        ]
        return opcoes[-1] if opcoes else None

    def _abrir(self, veiculo: Veiculo, carga: Carga) -> None:
        self.livres[veiculo.tipo] -= 1
        self.rotas.append(RotaDia(veiculo, [carga], self.r.km_total([carga])))

    def _trocar_veiculo(self, rota: RotaDia, novo: Veiculo) -> None:
        self.livres[rota.veiculo.tipo] += 1
        self.livres[novo.tipo] -= 1
        rota.veiculo = novo

    # --- melhoria -------------------------------------------------------

    def _melhorar(self) -> None:
        mudou = True
        while mudou:
            self._reordenar_alteradas()
            mudou = self._mover_paradas()

    def _reordenar_alteradas(self) -> None:
        for rota in self.rotas:
            if rota.reordenar:
                self._reordenar(rota)
                rota.reordenar = False

    def _reordenar(self, rota: RotaDia) -> None:
        """2-opt: inverte pedaços do caminho enquanto isso encurtar a rota."""
        melhorou = True
        while melhorou:
            melhorou = False
            n = len(rota.cargas)
            for i in range(n - 1):
                for j in range(i + 2, n + 1):
                    nova = rota.cargas[:i] + rota.cargas[i:j][::-1] + rota.cargas[j:]
                    km = self.r.km_total(nova)
                    if km < rota.km - FOLGA and self._trechos_ok(nova):
                        rota.cargas, rota.km = nova, km
                        melhorou = True
        veiculo = self._veiculo_para(rota.cargas, rota.km, atual=rota.veiculo)
        if veiculo is not None and custo_rota(veiculo, rota.km) < rota.custo:
            self._trocar_veiculo(rota, veiculo)

    def _trechos_ok(self, cargas: Sequence[Carga]) -> bool:
        return all(self.r.trecho_permitido(a.local, b.local) for a, b in zip(cargas, cargas[1:]))

    def _mover_paradas(self) -> bool:
        """Passa paradas para outras rotas sempre que o custo total cair."""
        mudou = False
        for de in list(self.rotas):
            i = 0
            while i < len(de.cargas):
                if self._mover(de, i):
                    mudou = True
                    self._reordenar_alteradas()
                    i = 0  # a rota mudou: olha de novo desde o começo
                else:
                    i += 1
        return mudou

    def _mover(self, de: RotaDia, i: int) -> bool:
        carga = de.cargas[i]
        sobra = de.cargas[:i] + de.cargas[i + 1 :]
        if not self._trechos_ok(sobra):
            return False
        return any(
            self._tentar_mover(de, sobra, para, carga) for para in self.rotas if para is not de
        )

    def _tentar_mover(
        self, de: RotaDia, sobra: list[Carga], para: RotaDia, carga: Carga
    ) -> bool:
        if not self.r.combina(carga, para.cargas):
            return False
        posicao = self._melhor_posicao(para.cargas, para.km, carga)
        if posicao is None:
            return False
        onde, km_para = posicao
        destino = [*para.cargas[:onde], carga, *para.cargas[onde:]]

        livres = self.livres.copy()
        self.livres[de.veiculo.tipo] += 1
        self.livres[para.veiculo.tipo] += 1
        veiculo_para = self._veiculo_para(destino, km_para)
        if veiculo_para is not None:
            self.livres[veiculo_para.tipo] -= 1
            km_de = self.r.km_total(sobra) if sobra else 0.0
            veiculo_de = self._veiculo_para(sobra, km_de) if sobra else None
            if not sobra or veiculo_de is not None:
                novo_para = custo_rota(veiculo_para, km_para)
                novo_de = custo_rota(veiculo_de, km_de) if veiculo_de else (0.0, 0.0)
                ganho = tuple(
                    a + b - c - d for a, b, c, d in zip(de.custo, para.custo, novo_de, novo_para)
                )
                if ganho[0] > FOLGA or (abs(ganho[0]) <= FOLGA and ganho[1] > FOLGA):
                    para.cargas, para.km, para.veiculo = destino, km_para, veiculo_para
                    para.reordenar = de.reordenar = True
                    if veiculo_de is None:
                        de.cargas = []
                        self.rotas = [x for x in self.rotas if x is not de]
                    else:
                        self.livres[veiculo_de.tipo] -= 1
                        de.cargas, de.km, de.veiculo = sobra, km_de, veiculo_de
                    return True
        self.livres = livres
        return False
