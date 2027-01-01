"""Caso de uso: ler uma fonte, validar tudo e entregar DadosEntrada.

Devolve objetos, não imprime nada. Linha de comando, tela ou API usam o mesmo.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum

from roteirizador.aplicacao.esquema import ESQUEMAS, REFERENCIAS, EsquemaTabela
from roteirizador.aplicacao.leitores import numero_ambiguo, vazio
from roteirizador.aplicacao.texto import normalizar_nome
from roteirizador.dominio.modelos import DadosEntrada
from roteirizador.portas.fonte_dados import FonteDados, Tabela


class Nivel(Enum):
    ERRO = "erro"
    AVISO = "aviso"


@dataclass(frozen=True)
class Problema:
    nivel: Nivel
    tabela: str
    mensagem: str
    linha: int | None = None
    campo: str | None = None


@dataclass(frozen=True)
class ResultadoCarga:
    dados: DadosEntrada | None  # None quando há pelo menos um erro
    problemas: tuple[Problema, ...]

    @property
    def erros(self) -> tuple[Problema, ...]:
        return tuple(p for p in self.problemas if p.nivel is Nivel.ERRO)

    @property
    def avisos(self) -> tuple[Problema, ...]:
        return tuple(p for p in self.problemas if p.nivel is Nivel.AVISO)


def carregar_dados(fonte: FonteDados) -> ResultadoCarga:
    return _Carga(fonte.ler()).executar()


class _Carga:
    def __init__(self, tabelas: Mapping[str, Tabela]) -> None:
        self.tabelas = tabelas
        self.problemas: list[Problema] = []
        # tabela -> [(número da linha, valores convertidos)]; inclui linhas com erro
        self.linhas: dict[str, list[tuple[int, dict[str, object]]]] = {}
        self.modelos: dict[str, list[object]] = {}

    def executar(self) -> ResultadoCarga:
        conhecidas = {e.nome for e in ESQUEMAS}
        for nome in self.tabelas:
            if nome not in conhecidas:
                self._aviso(nome, "tabela desconhecida, ignorada")

        for esquema in ESQUEMAS:
            self._converter(esquema)
        self._conferir_localizacao()
        self._conferir_referencias()

        if any(p.nivel is Nivel.ERRO for p in self.problemas):
            return ResultadoCarga(None, tuple(self.problemas))

        dados = DadosEntrada(**{nome: tuple(itens) for nome, itens in self.modelos.items()})
        self._conferir_negocio(dados)
        if any(p.nivel is Nivel.ERRO for p in self.problemas):
            return ResultadoCarga(None, tuple(self.problemas))
        return ResultadoCarga(dados, tuple(self.problemas))

    def _erro(self, tabela: str, msg: str, linha: int | None = None, campo: str | None = None):
        self.problemas.append(Problema(Nivel.ERRO, tabela, msg, linha, campo))

    def _aviso(self, tabela: str, msg: str, linha: int | None = None, campo: str | None = None):
        self.problemas.append(Problema(Nivel.AVISO, tabela, msg, linha, campo))

    def _converter(self, esquema: EsquemaTabela) -> None:
        self.linhas[esquema.nome] = []
        self.modelos[esquema.nome] = []
        tabela = self.tabelas.get(esquema.nome)
        if tabela is None:
            if esquema.obrigatoria:
                self._erro(esquema.nome, "tabela obrigatória não encontrada")
            return

        colunas = self._mapear_colunas(esquema, tabela)
        if colunas is None:
            return
        if not tabela.linhas:
            if esquema.obrigatoria:
                self._erro(esquema.nome, "tabela obrigatória sem nenhuma linha")
            return

        vistos: dict[tuple, int] = {}
        for linha in tabela.linhas:
            valores: dict[str, object] = {}
            valida = True
            for campo in esquema.campos:
                bruto = linha.valores.get(colunas[campo.nome]) if campo.nome in colunas else None
                if vazio(bruto):
                    if campo.obrigatorio:
                        self._erro(esquema.nome, "valor obrigatório vazio", linha.numero, campo.nome)
                        valida = False
                    continue
                try:
                    valores[campo.nome] = campo.ler(bruto)
                except ValueError as erro:
                    self._erro(esquema.nome, str(erro), linha.numero, campo.nome)
                    valida = False
                    continue
                if campo.avisar_ambiguo and numero_ambiguo(bruto):
                    self._aviso(
                        esquema.nome,
                        f"'{bruto}' foi lido com ponto decimal; se for milhar, escreva sem o ponto",
                        linha.numero,
                        campo.nome,
                    )

            self.linhas[esquema.nome].append((linha.numero, valores))
            if esquema.chave and all(c in valores for c in esquema.chave):
                chave = tuple(valores[c] for c in esquema.chave)
                if chave in vistos:
                    self._erro(
                        esquema.nome,
                        f"{' / '.join(map(str, chave))} já aparece na linha {vistos[chave]}",
                        linha.numero,
                        esquema.chave[0],
                    )
                    valida = False
                else:
                    vistos[chave] = linha.numero
            if valida:
                self.modelos[esquema.nome].append(esquema.modelo(**valores))

    def _mapear_colunas(self, esquema: EsquemaTabela, tabela: Tabela) -> dict[str, str] | None:
        """Nome do campo -> nome da coluna na origem. None se faltar alguma obrigatória."""
        por_nome: dict[str, str] = {}
        completo = True
        for coluna in tabela.colunas:
            nome = normalizar_nome(coluna)
            if nome in por_nome:
                self._erro(esquema.nome, f"coluna '{coluna}' repetida")
                completo = False
            por_nome[nome] = coluna

        mapa: dict[str, str] = {}
        usadas: set[str] = set()
        # Nome oficial tem preferência; só depois os apelidos
        for campo in esquema.campos:
            if campo.nome in por_nome:
                mapa[campo.nome] = por_nome[campo.nome]
                usadas.add(campo.nome)
        for campo in esquema.campos:
            if campo.nome in mapa:
                continue
            apelido = next((a for a in campo.apelidos if a in por_nome and a not in usadas), None)
            if apelido:
                mapa[campo.nome] = por_nome[apelido]
                usadas.add(apelido)
            elif campo.obrigatorio:
                self._erro(esquema.nome, f"coluna obrigatória '{campo.nome}' não encontrada")
                completo = False

        for nome, coluna in por_nome.items():
            if nome not in usadas:
                self._aviso(esquema.nome, f"coluna '{coluna}' desconhecida, ignorada")
        return mapa if completo else None

    def _conferir_localizacao(self) -> None:
        """Cada local precisa da coordenada completa ou de endereço, cidade e UF."""
        com_erro = {
            (p.linha, p.campo)
            for p in self.problemas
            if p.nivel is Nivel.ERRO and p.tabela == "locais"
        }
        for numero, valores in self.linhas["locais"]:
            # Valor preenchido errado já tem o próprio erro; não conta como ausente
            ausentes = [
                campo
                for campo in ("latitude", "longitude", "endereco", "cidade", "uf")
                if campo not in valores and (numero, campo) not in com_erro
            ]
            sem_latitude, sem_longitude = "latitude" in ausentes, "longitude" in ausentes
            if sem_latitude and sem_longitude:
                faltam = [c for c in ausentes if c not in ("latitude", "longitude")]
                for campo in faltam:
                    self._erro("locais", "obrigatório para local sem coordenada", numero, campo)
                if not faltam:
                    self._aviso(
                        "locais",
                        "local sem coordenada; não entra em rota até o endereço ser geocodificado",
                        numero,
                        "latitude",
                    )
            elif sem_latitude and "longitude" in valores:
                self._erro("locais", "só longitude foi informada", numero, "latitude")
            elif sem_longitude and "latitude" in valores:
                self._erro("locais", "só latitude foi informada", numero, "longitude")

    def _conferir_referencias(self) -> None:
        for (tabela, campo), (alvo, chave) in REFERENCIAS.items():
            conhecidos = {v[chave] for _, v in self.linhas[alvo] if chave in v}
            if not conhecidos:
                continue  # a tabela de destino já tem o próprio erro
            for numero, valores in self.linhas[tabela]:
                valor = valores.get(campo)
                if valor is not None and valor not in conhecidos:
                    self._erro(tabela, f"'{valor}' não existe em {alvo}", numero, campo)

    def _conferir_negocio(self, dados: DadosEntrada) -> None:
        for local in dados.locais:
            if local.latitude == 0 and local.longitude == 0:
                self._aviso("locais", f"'{local.id}' está na coordenada 0,0; confira")

        for (numero, valores) in self.linhas["demandas"]:
            if valores["volume"] == 0:
                self._aviso("demandas", "volume zero, não vai gerar entrega", numero, "volume")
        if all(d.volume == 0 for d in dados.demandas):
            self._erro("demandas", "nenhuma demanda com volume maior que zero")

        capacidade = {v.tipo: v.capacidade for v in dados.veiculos}
        maior = max(capacidade.values())
        limite = {
            loc.id: capacidade[loc.veiculo_maximo] if loc.veiculo_maximo else maior
            for loc in dados.locais
        }
        for (numero, valores) in self.linhas["demandas"]:
            if valores["volume"] > limite[valores["local"]]:
                self._aviso(
                    "demandas",
                    f"volume {valores['volume']:g} de '{valores['local']}' não cabe em uma viagem "
                    f"(maior veículo permitido leva {limite[valores['local']]:g})",
                    numero,
                    "volume",
                )

        paradas: set[tuple[str, str]] = set()
        for (numero, valores) in self.linhas["historico"]:
            par = (valores["rota"], valores["local"])
            if par in paradas:
                self._aviso("historico", f"'{par[1]}' se repete na rota {par[0]}", numero, "local")
            paradas.add(par)

        if not dados.distancias:
            self._aviso("distancias", "não informadas; serão estimadas em linha reta")
