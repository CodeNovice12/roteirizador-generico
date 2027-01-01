"""Tela de demonstração. Só exibe: ler, validar, planejar e montar tabelas é do núcleo.

Como rodar, a partir da raiz do projeto: python -m streamlit run demo/app.py
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

import folium
import pandas as pd
import streamlit as st
from folium.plugins import PolyLineOffset

from roteirizador.adaptadores.cenarios_toml import ler_cenarios
from roteirizador.adaptadores.excel_saida import SaidaExcel
from roteirizador.adaptadores.fabrica import abrir_fonte
from roteirizador.aplicacao.carregar_dados import Problema, carregar_dados
from roteirizador.aplicacao.cenarios import Cenario, ErroCenario, comparar_cenarios
from roteirizador.aplicacao.relatorio import montar_relatorio
from roteirizador.aplicacao.visao_mapa import VisaoMapa, montar_visao
from roteirizador.portas.fonte_dados import ErroFonte
from roteirizador.portas.saida import ErroSaida, Formato, TabelaSaida

EXEMPLOS = Path(__file__).resolve().parents[1] / "exemplos"
CENARIOS = EXEMPLOS / "cenarios"
NOMES = {"distribuidora-ficticia": "Distribuidora fictícia"}
# Ordem pensada para daltonismo; a etiqueta com o código da rota completa a identificação
CORES = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
TRACOS = (None, "10 8", "2 8")  # muda quando as cores se repetem
ESCURO = "#191919"
ALTURA_ETIQUETA = 20


@dataclass(frozen=True)
class Resultado:
    titulo: str
    visao: VisaoMapa
    tabelas: dict[str, TabelaSaida]
    avisos: tuple[Problema, ...]
    excel: bytes
    mapa: str  # página HTML pronta


def main() -> None:
    st.set_page_config(page_title="Roteirizador: demonstração", page_icon="🚚", layout="wide")
    st.title("Roteirizador de entregas")
    st.caption("Demonstração com dados fictícios.")
    try:
        cenarios = {c.nome: c for c in ler_cenarios(CENARIOS)}
    except ErroCenario as erro:
        st.error(f"Não foi possível ler os cenários de exemplo: {erro}")
        return
    exemplos = sorted(p for p in EXEMPLOS.iterdir() if p.is_dir() and p != CENARIOS)

    with st.sidebar:
        exemplo = st.selectbox(
            "Dados de exemplo", exemplos, format_func=_nome, key="exemplo", on_change=_limpar
        )
        cenario = cenarios[
            st.selectbox("Cenário", list(cenarios), key="cenario", on_change=_limpar)
        ]
        st.caption(cenario.descricao)
        if st.button("Gerar rotas", key="gerar", type="primary", width="stretch"):
            _limpar()
            with st.spinner("Calculando as rotas..."):
                _gerar(exemplo, cenario)

    resultado = st.session_state.get("resultado")
    if resultado is None:
        st.info("Escolha os dados e o cenário ao lado e clique em **Gerar rotas**.")
        return
    _mostrar(resultado)


def _nome(pasta: Path) -> str:
    return NOMES.get(pasta.name, pasta.name.replace("-", " ").capitalize())


def _limpar() -> None:
    """O resultado na tela sempre corresponde ao que está escolhido."""
    st.session_state.pop("resultado", None)


def _gerar(exemplo: Path, cenario: Cenario) -> None:
    try:
        carga = carregar_dados(abrir_fonte(exemplo))
        if carga.dados is None:
            st.error("Os dados de exemplo têm erros: " + "; ".join(p.mensagem for p in carga.erros))
            return
        calculado = comparar_cenarios(carga.dados, [cenario])[0]
        tabelas = montar_relatorio(calculado.plano, calculado.dados, cenario.parametros)
        with TemporaryDirectory() as pasta:
            excel = SaidaExcel().gravar(tabelas, Path(pasta)).read_bytes()
    except (ErroFonte, ErroCenario, ErroSaida) as erro:
        st.error(f"Não foi possível gerar as rotas: {erro}")
        return
    visao = montar_visao(calculado.plano, calculado.dados)
    st.session_state["resultado"] = Resultado(
        f"{_nome(exemplo)}: {cenario.nome}",
        visao,
        {t.nome: t for t in tabelas},
        carga.avisos,
        excel,
        _desenhar(visao).get_root().render(),
    )


def _mostrar(resultado: Resultado) -> None:
    visao, resumo = resultado.visao, resultado.visao.resumo
    titulo, botao = st.columns([3, 1], vertical_alignment="center")
    titulo.subheader(resultado.titulo)
    botao.download_button(
        "Baixar Excel", resultado.excel, "rotas.xlsx", on_click="ignore", width="stretch",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    numeros = (
        ("Rotas", str(resumo.rotas)),
        ("Km", _numero(resumo.km, 1)),
        ("Custo", f"R$ {_numero(resumo.custo, 2)}"),
        ("Ocupação", f"{resumo.ocupacao:.0%}"),
        ("Volume não atendido", _numero(resumo.volume_nao_atendido)),
    )
    for coluna, (rotulo, valor) in zip(st.columns(len(numeros)), numeros):
        coluna.metric(rotulo, valor)

    st.iframe(resultado.mapa, height=520, alt="Mapa com as rotas de entrega")
    st.caption(
        "As linhas são retas e mostram a ordem das entregas, não o caminho pelas ruas. "
        "Na etiqueta, R03·2 é a segunda parada da rota R03. O quadro no canto do mapa liga e "
        "desliga cada rota."
    )
    for n in visao.nao_atendidos_sem_posicao:
        st.warning(f"**{n.local} {n.nome}** não aparece no mapa: {n.motivo}.")

    st.subheader("Não atendidos")
    if visao.nao_atendidos:
        _tabela(resultado.tabelas["Não atendidos"])
    else:
        st.success("Todas as entregas entraram em alguma rota.")

    st.subheader("Rotas")
    _tabela(resultado.tabelas["Rotas"])
    if visao.rotas:
        st.subheader("Paradas por rota")
        for aba, rota in zip(st.tabs([f"{r.codigo} {r.veiculo}" for r in visao.rotas]), visao.rotas):
            with aba:
                _tabela(resultado.tabelas["Paradas"], rota.codigo)
    if resultado.avisos:
        with st.expander(f"Avisos sobre os dados ({len(resultado.avisos)})"):
            for p in resultado.avisos:
                onde = p.tabela + (f", linha {p.linha}" if p.linha is not None else "")
                st.markdown(f"- **{onde}**: {p.mensagem}")


def _desenhar(visao: VisaoMapa) -> folium.Map:
    mapa = folium.Map(tiles=None, control_scale=True)
    folium.TileLayer("OpenStreetMap", control=False).add_to(mapa)
    empilhadas: Counter = Counter()  # etiquetas já postas em cada posição
    trechos: Counter = Counter()  # rotas que já passaram em cada trecho

    for i, rota in enumerate(visao.rotas):
        cor, traco = CORES[i % len(CORES)], TRACOS[i // len(CORES) % len(TRACOS)]
        nome = f"{rota.codigo} {escape(rota.veiculo)}"
        camada = folium.FeatureGroup(name=_legenda(cor, nome)).add_to(mapa)
        # Trechos repetidos são desenhados lado a lado, para uma rota não esconder a outra
        desta = {frozenset(par) for par in zip(rota.trajeto, rota.trajeto[1:])}
        vizinhas = max(trechos[t] for t in desta)
        trechos.update(desta)
        PolyLineOffset(
            rota.trajeto, offset=5 * vizinhas, color=cor, weight=4, opacity=0.9, dash_array=traco,
            tooltip=f"<b>{nome}</b><br>{_numero(rota.km, 1)} km, R$ {_numero(rota.custo, 2)}, "
            f"{rota.ocupacao:.0%} de ocupação",
        ).add_to(camada)
        for p in rota.paradas:
            _etiqueta(
                p.posicao, f"{rota.codigo}·{p.ordem}", cor, empilhadas,
                f"<b>{escape(p.local)} {escape(p.nome)}</b><br>{nome}, parada {p.ordem}"
                f"<br>Volume {_numero(p.volume)}",
            ).add_to(camada)

    if visao.nao_atendidos_no_mapa:
        camada = folium.FeatureGroup(name=_legenda(ESCURO, "Não atendidos")).add_to(mapa)
        for n in visao.nao_atendidos_no_mapa:
            parte = "Atendido só em parte" if n.atendido_em_parte else "Não atendido"
            _etiqueta(
                n.posicao, f"✕ faltou {_numero(n.volume)}", ESCURO, empilhadas,
                f"<b>{escape(n.local)} {escape(n.nome)}</b><br>{parte}: faltou "
                f"{_numero(n.volume)}<br>{escape(n.motivo)}",
                invertida=True,
            ).add_to(camada)

    cd = visao.origem
    folium.Marker(
        cd.posicao,
        tooltip=f"<b>{escape(cd.local)} {escape(cd.nome)}</b><br>Saída e volta de todas as rotas",
        icon=folium.DivIcon(
            icon_size=(40, 54), icon_anchor=(20, 54),  # acima do ponto, sem cobrir entregas vizinhas
            html=f'<div style="background:{ESCURO};color:#fff;border:3px solid #fff;'
            "border-radius:6px;box-shadow:0 1px 5px #0009;font:bold 14px/24px sans-serif;"
            'text-align:center">CD</div>'
            f'<div style="width:3px;height:24px;margin:auto;background:{ESCURO}"></div>',
        ),
        z_index_offset=1000,
    ).add_to(mapa)
    folium.LayerControl(collapsed=False).add_to(mapa)
    mapa.fit_bounds(visao.limites, padding=(40, 40))
    return mapa


def _legenda(cor: str, nome: str) -> str:
    return f'<span style="color:{cor}">&#9632;</span> {nome}'


def _etiqueta(posicao, texto, cor, empilhadas, dica, invertida=False) -> folium.Marker:
    """Etiquetas no mesmo local são empilhadas, para uma não esconder a outra."""
    nivel = empilhadas[posicao]
    empilhadas[posicao] += 1
    fundo = cor if invertida else "#fff"
    letra = "#fff" if invertida else ESCURO
    return folium.Marker(
        posicao,
        tooltip=dica,
        icon=folium.DivIcon(
            icon_size=(0, 0), icon_anchor=(0, ALTURA_ETIQUETA // 2 - nivel * ALTURA_ETIQUETA),
            html=f'<div style="display:inline-block;transform:translateX(-50%);background:{fundo};'
            f"color:{letra};border:2px solid {cor};border-radius:9px;padding:0 6px;"
            'white-space:nowrap;font:bold 11px/15px sans-serif">'
            f"{texto}</div>",
        ),
    )


def _tabela(tabela: TabelaSaida, rota: str | None = None) -> None:
    titulos = [c.titulo for c in tabela.colunas]
    quadro = pd.DataFrame(tabela.linhas, columns=titulos)
    if rota is not None:
        quadro = quadro[quadro["Rota"] == rota].drop(columns=["Rota", "Data", "Veículo"])
    formatos = {
        Formato.DATA: lambda v: f"{v:%d/%m/%Y}" if pd.notna(v) else "",
        Formato.INTEIRO: "{:.0f}",
        Formato.DECIMAL: lambda v: _numero(v, 2),
        Formato.PERCENTUAL: "{:.0%}",
    }
    usados = {
        c.titulo: formatos[c.formato]
        for c in tabela.colunas
        if c.formato in formatos and c.titulo in quadro
    }
    st.dataframe(quadro.style.format(usados, na_rep=""), hide_index=True)


def _numero(valor: float, casas: int | None = None) -> str:
    """Formato brasileiro. Sem casas definidas, mostra decimais só se existirem."""
    texto = f"{valor:,.{casas}f}" if casas is not None else f"{round(valor, 2):,}".removesuffix(".0")
    return texto.translate(str.maketrans(",.", ".,"))


main()
