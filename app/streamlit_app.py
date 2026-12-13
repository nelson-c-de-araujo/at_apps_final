import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

RAIZ_PROJETO = Path(__file__).resolve().parent.parent
if str(RAIZ_PROJETO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROJETO))

from app.agent_service import perguntar_ao_agente
from app.llm_service import narrar_partida, sumarizar_partida
from app.statsbomb_service import (
    buscar_dados_partida,
    comparar_jogadores,
    estatisticas_gerais_times,
    extrair_eventos_principais,
    filtrar_eventos,
    gerar_perfil_jogador,
    listar_assistencias_com_xa,
    listar_competicoes,
    listar_jogadores_com_posicao,
    listar_partidas,
    obter_coordenadas_eventos,
)

st.set_page_config(page_title="Análise de Partidas de Futebol", page_icon="⚽", layout="wide")


@st.cache_data(show_spinner=False)
def carregar_competicoes_cache():
    return listar_competicoes()


@st.cache_data(show_spinner=False)
def carregar_partidas_cache(competition_id: int, season_id: int):
    return listar_partidas(competition_id, season_id)


@st.cache_data(show_spinner=False)
def carregar_eventos_cache(match_id: int):
    return buscar_dados_partida(match_id)


def desenhar_campo_plotly(df_coords: pd.DataFrame, titulo: str, usar_xg: bool = True) -> go.Figure:
    """Desenha um campo de futebol (120x80) com os eventos plotados."""
    fig = go.Figure()

    fig.add_shape(type="rect", x0=0, y0=0, x1=120, y1=80, fillcolor="#1e6b3a", line=dict(color="white", width=2), layer="below")
    fig.add_shape(type="line", x0=60, y0=0, x1=60, y1=80, line=dict(color="white", width=2), layer="below")
    fig.add_shape(type="circle", x0=50, y0=30, x1=70, y1=50, line=dict(color="white", width=2), layer="below")
    fig.add_shape(type="rect", x0=0, y0=18, x1=18, y1=62, line=dict(color="white", width=2), layer="below")
    fig.add_shape(type="rect", x0=102, y0=18, x1=120, y1=62, line=dict(color="white", width=2), layer="below")

    if not df_coords.empty:
        cores = [
            "#00f5d4" if outcome == "Goal" else "#ffd166"
            for outcome in df_coords.get("shot_outcome", [""] * len(df_coords))
        ]
        if usar_xg:
            tamanhos = [max(9, min(28, float(xg) * 45)) for xg in df_coords.get("xg", [0.05] * len(df_coords))]
            textos = [
                f"Min {m}' | {p} ({t}) | xG: {xg:.2f}"
                for m, p, t, xg in zip(
                    df_coords.get("minute", []),
                    df_coords.get("player", []),
                    df_coords.get("team", []),
                    df_coords.get("xg", [0.0] * len(df_coords)),
                )
            ]
        else:
            tamanhos = 8
            textos = [
                f"Min {m}' | {p} ({t})"
                for m, p, t in zip(
                    df_coords.get("minute", []),
                    df_coords.get("player", []),
                    df_coords.get("team", []),
                )
            ]
        fig.add_trace(
            go.Scatter(
                x=df_coords["x"],
                y=df_coords["y"],
                mode="markers",
                marker=dict(size=tamanhos, color=cores, line=dict(width=1, color="black")),
                text=textos,
                hoverinfo="text",
                name="Eventos",
            )
        )

    fig.update_layout(
        title=titulo,
        xaxis=dict(range=[0, 120], showgrid=False, zeroline=False, visible=False),
        yaxis=dict(range=[0, 80], showgrid=False, zeroline=False, visible=False, scaleanchor="x", scaleratio=1),
        height=420,
        margin=dict(l=10, r=10, t=40, b=10),
    )
    return fig


st.title("⚽ Análise Inteligente de Partidas de Futebol")
st.caption("StatsBombPy + FastAPI + LLM + LangChain ReAct Agent + Streamlit")

with st.sidebar:
    st.header("⚙️ Seleção da Partida")
    modo_busca = st.radio("Como deseja buscar?", ["Por Campeonato", "Por ID da Partida"], horizontal=True)

    match_id_selecionado = 3869685

    if modo_busca == "Por Campeonato":
        competicoes = carregar_competicoes_cache()
        if competicoes:
            df_comp = pd.DataFrame(competicoes)
            nomes_camp = sorted(df_comp["competition_name"].unique().tolist())
            camp_escolhido = st.selectbox("Campeonato", options=nomes_camp)

            df_temp = df_comp[df_comp["competition_name"] == camp_escolhido]
            temporadas = df_temp["season_name"].tolist()
            temp_escolhida = st.selectbox("Temporada", options=temporadas)

            linha_comp = df_temp[df_temp["season_name"] == temp_escolhida].iloc[0]
            partidas = carregar_partidas_cache(int(linha_comp["competition_id"]), int(linha_comp["season_id"]))
            if partidas:
                opcoes_partidas = {p["label"]: p["match_id"] for p in partidas}
                label_escolhida = st.selectbox("Partida", options=list(opcoes_partidas.keys()))
                match_id_selecionado = opcoes_partidas[label_escolhida]
            else:
                st.warning("Nenhuma partida encontrada para esta temporada.")
        else:
            st.warning("Não foi possível carregar os campeonatos.")
    else:
        match_id_selecionado = int(
            st.number_input("ID da Partida (StatsBomb)", min_value=1, value=3869685, step=1)
        )

    carregar = st.button("Carregar Partida", type="primary", width="stretch")

if carregar or "df_eventos" in st.session_state:
    if carregar:
        with st.spinner("Carregando eventos da partida..."):
            try:
                st.session_state["df_eventos"] = carregar_eventos_cache(int(match_id_selecionado))
                st.session_state["match_id_atual"] = int(match_id_selecionado)
                st.session_state.pop("narracao_atual", None)
            except Exception as err:
                st.error(f"Erro ao carregar partida: {err}")
                st.stop()

    df_eventos = st.session_state["df_eventos"]
    match_id_atual = st.session_state.get("match_id_atual", int(match_id_selecionado))
    eventos = extrair_eventos_principais(df_eventos)
    times = eventos["times"]
    placar = eventos["placar"]

    if len(times) >= 2:
        c1, c2, c3 = st.columns([2, 1, 2])
        c1.metric(times[0], placar.get(times[0], 0))
        c2.markdown("<h2 style='text-align: center;'>x</h2>", unsafe_allow_html=True)
        c3.metric(times[1], placar.get(times[1], 0))

    st.divider()

    aba_resumo, aba_eventos, aba_perfil, aba_comparar, aba_agente = st.tabs([
        "📝 Resumo e Narração",
        "🔎 Explorar Eventos",
        "🏃 Perfil e Campo",
        "⚔️ Comparar Jogadores",
        "🤖 Agente ReAct",
    ])

    with aba_resumo:
        st.subheader("📝 Resumo da Partida")
        st.info(sumarizar_partida(eventos))

        st.subheader("🎙️ Narração Personalizada")
        col_est, col_btn = st.columns([3, 1])
        estilo = col_est.selectbox(
            "Estilo de Narração",
            options=["formal", "humoristico", "tecnico"],
            format_func=lambda x: {"formal": "Formal", "humoristico": "Humorístico", "tecnico": "Técnico"}[x],
            label_visibility="collapsed",
        )
        if col_btn.button("Gerar Narração", type="primary", width="stretch"):
            with st.spinner("Gerando narração..."):
                st.session_state["narracao_atual"] = {
                    "estilo": estilo,
                    "texto": narrar_partida(eventos, estilo=estilo),
                }

        if "narracao_atual" in st.session_state:
            st.caption(f"Estilo: {st.session_state['narracao_atual']['estilo'].capitalize()}")
            st.success(st.session_state["narracao_atual"]["texto"])

        st.subheader("📊 Estatísticas Gerais dos Times")
        stats_times = estatisticas_gerais_times(df_eventos)
        if stats_times:
            st.dataframe(pd.DataFrame(stats_times), width="stretch", hide_index=True)

        st.subheader("⏱️ Momentos Importantes")
        momentos = []
        for g in eventos["gols"]:
            momentos.append({"Minuto": g["minuto"], "Tipo": "⚽ Gol", "Jogador": g["jogador"], "Time": g["time"]})
        for c in eventos["cartoes"]:
            momentos.append({"Minuto": c["minuto"], "Tipo": f"🟨 {c['cartao']}", "Jogador": c["jogador"], "Time": c["time"]})
        if momentos:
            st.dataframe(pd.DataFrame(momentos).sort_values("Minuto"), width="stretch", hide_index=True)

        st.subheader("🎯 Assistências e Passes-Chave (xA)")
        assistencias_xa = listar_assistencias_com_xa(df_eventos)
        if assistencias_xa:
            st.dataframe(pd.DataFrame(assistencias_xa), width="stretch", hide_index=True)
        else:
            st.write("Nenhuma assistência ou passe-chave registrado.")

    with aba_eventos:
        st.subheader("Filtros de Eventos")
        f1, f2, f3 = st.columns(3)
        tipo_filtro = f1.selectbox("Tipo de Evento", ["Todos", "Goal", "Card", "Shot", "Pass"])
        time_filtro = f2.selectbox("Time", ["Todos"] + times)
        periodo_filtro = f3.selectbox("Período", ["Todos", "1º Tempo", "2º Tempo", "Prorrogação"])

        mapa_periodo = {"Todos": None, "1º Tempo": 1, "2º Tempo": 2, "Prorrogação": 3}
        df_filtrado = filtrar_eventos(
            df_eventos,
            tipo=None if tipo_filtro == "Todos" else tipo_filtro,
            time=None if time_filtro == "Todos" else time_filtro,
            periodo=mapa_periodo[periodo_filtro],
        )
        colunas_exibir = [c for c in ["minute", "period", "team", "player", "type", "shot_outcome"] if c in df_filtrado.columns]
        st.caption(f"Total de eventos encontrados: {len(df_filtrado)}")
        st.dataframe(df_filtrado[colunas_exibir].head(100), width="stretch", hide_index=True)

    with aba_perfil:
        mapa_jogadores = listar_jogadores_com_posicao(df_eventos)
        jogadores = list(mapa_jogadores.keys())
        if jogadores:
            col_sel, col_tipo_mapa = st.columns([2, 1])
            jogador_escolhido = col_sel.selectbox(
                "Selecione um jogador",
                options=jogadores,
                format_func=lambda nome: mapa_jogadores[nome],
            )
            tipo_mapa = col_tipo_mapa.selectbox("Eventos no campo", ["Shot", "Pass"])

            perfil = gerar_perfil_jogador(df_eventos, jogador_escolhido)
            m1, m2, m3, m4, m5, m6, m7, m8 = st.columns(8)
            m1.metric("Passes", perfil["passes"])
            m2.metric("Finalizações", perfil["finalizacoes"])
            m3.metric("Desarmes", perfil["desarmes"])
            m4.metric("Gols", perfil["gols"])
            m5.metric("xG", perfil["xg"])
            m6.metric("Assistências", perfil["assistencias"])
            m7.metric("xA", perfil["xa"])
            m8.metric("Minutos", perfil["minutos_jogados"])

            col_graf, col_campo = st.columns(2)
            with col_graf:
                df_stats = pd.DataFrame({
                    "Estatística": ["Passes", "Finalizações", "Desarmes", "Gols"],
                    "Valor": [perfil["passes"], perfil["finalizacoes"], perfil["desarmes"], perfil["gols"]],
                })
                fig_bar = px.bar(df_stats, x="Estatística", y="Valor", color="Estatística", title=f"Estatísticas de {perfil['nome_jogador']}")
                st.plotly_chart(fig_bar, width="stretch")

            with col_campo:
                df_coords = obter_coordenadas_eventos(df_eventos, tipo=tipo_mapa, jogador=jogador_escolhido)
                eh_shot = tipo_mapa == "Shot"
                titulo_campo = (
                    f"Mapa de Finalizações (tamanho = xG) — {perfil['nome_jogador']}"
                    if eh_shot
                    else f"Mapa de Passes — {perfil['nome_jogador']}"
                )
                fig_campo = desenhar_campo_plotly(df_coords, titulo_campo, usar_xg=eh_shot)
                st.plotly_chart(fig_campo, width="stretch")

    with aba_comparar:
        mapa_jogadores = listar_jogadores_com_posicao(df_eventos)
        jogadores = list(mapa_jogadores.keys())
        if len(jogadores) >= 2:
            c_a, c_b = st.columns(2)
            jog_a = c_a.selectbox(
                "Jogador A",
                options=jogadores,
                index=0,
                format_func=lambda nome: mapa_jogadores[nome],
            )
            jog_b = c_b.selectbox(
                "Jogador B",
                options=jogadores,
                index=min(1, len(jogadores) - 1),
                format_func=lambda nome: mapa_jogadores[nome],
            )

            comp = comparar_jogadores(df_eventos, jog_a, jog_b)
            pa, pb = comp["jogador_a"], comp["jogador_b"]

            df_comp = pd.DataFrame({
                "Estatística": ["Passes", "Finalizações", "Desarmes", "Gols", "Minutos"],
                pa["nome_jogador"]: [pa["passes"], pa["finalizacoes"], pa["desarmes"], pa["gols"], pa["minutos_jogados"]],
                pb["nome_jogador"]: [pb["passes"], pb["finalizacoes"], pb["desarmes"], pb["gols"], pb["minutos_jogados"]],
            })
            st.dataframe(df_comp, width="stretch", hide_index=True)

            df_melt = df_comp[df_comp["Estatística"] != "Minutos"].melt(
                id_vars="Estatística", var_name="Jogador", value_name="Quantidade"
            )
            fig_comp = px.bar(df_melt, x="Estatística", y="Quantidade", color="Jogador", barmode="group", title="Comparação Direta")
            st.plotly_chart(fig_comp, width="stretch")

    with aba_agente:
        col_titulo, col_limpar = st.columns([4, 1])
        col_titulo.subheader("🤖 Pergunte ao Agente ReAct (LangChain)")
        if col_limpar.button("Limpar conversa", width="stretch"):
            st.session_state["historico_agente"] = []

        st.caption("Exemplos: 'Quem deu mais passes na partida?' | 'Qual jogador teve mais finalizações no primeiro tempo?'")

        if "historico_agente" not in st.session_state:
            st.session_state["historico_agente"] = []

        for msg in st.session_state["historico_agente"]:
            with st.chat_message(msg["role"]):
                st.write(msg["content"])

        pergunta = st.text_input("Digite sua pergunta sobre a partida:")
        if st.button("Perguntar ao Agente", type="primary") and pergunta.strip():
            with st.spinner("Agente analisando os dados da partida..."):
                resposta = perguntar_ao_agente(
                    match_id_atual,
                    pergunta,
                    historico=st.session_state["historico_agente"],
                )
                st.session_state["historico_agente"].append({"role": "user", "content": pergunta})
                st.session_state["historico_agente"].append({"role": "assistant", "content": resposta})
                st.rerun()
else:
    st.info("Selecione um campeonato e uma partida na barra lateral e clique em **Carregar Partida**.")
