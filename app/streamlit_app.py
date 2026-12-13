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
    extrair_eventos_principais,
    filtrar_eventos,
    gerar_perfil_jogador,
    listar_jogadores_partida,
    obter_coordenadas_eventos,
)

st.set_page_config(page_title="Análise de Partidas de Futebol", page_icon="⚽", layout="wide")


def desenhar_campo_plotly(df_coords: pd.DataFrame, titulo: str) -> go.Figure:
    """Desenha um campo de futebol (120x80) com os eventos plotados."""
    fig = go.Figure()

    # Gramado e linhas do campo
    fig.add_shape(type="rect", x0=0, y0=0, x1=120, y1=80, fillcolor="#1e6b3a", line=dict(color="white", width=2), layer="below")
    fig.add_shape(type="line", x0=60, y0=0, x1=60, y1=80, line=dict(color="white", width=2), layer="below")
    fig.add_shape(type="circle", x0=50, y0=30, x1=70, y1=50, line=dict(color="white", width=2), layer="below")
    fig.add_shape(type="rect", x0=0, y0=18, x1=18, y1=62, line=dict(color="white", width=2), layer="below")
    fig.add_shape(type="rect", x0=102, y0=18, x1=120, y1=62, line=dict(color="white", width=2), layer="below")

    if not df_coords.empty:
        fig.add_trace(
            go.Scatter(
                x=df_coords["x"],
                y=df_coords["y"],
                mode="markers",
                marker=dict(size=10, color="#ffd166", line=dict(width=1, color="black")),
                text=[
                    f"Min {m}' | {p} ({t})"
                    for m, p, t in zip(
                        df_coords.get("minute", []),
                        df_coords.get("player", []),
                        df_coords.get("team", []),
                    )
                ],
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
    st.header("⚙️ Configuração")
    match_id = st.number_input(
        "ID da Partida (StatsBomb)",
        min_value=1,
        value=3869685,
        step=1,
        help="Exemplo: 3869685 (Final da Copa do Mundo 2022)",
    )
    estilo = st.selectbox(
        "Estilo de Narração",
        options=["formal", "humoristico", "tecnico"],
        format_func=lambda x: {"formal": "Formal", "humoristico": "Humorístico", "tecnico": "Técnico"}[x],
    )
    carregar = st.button("Carregar Partida", type="primary", use_container_width=True)

if carregar or "df_eventos" in st.session_state:
    if carregar:
        with st.spinner("Buscando dados da partida..."):
            try:
                st.session_state["df_eventos"] = buscar_dados_partida(int(match_id))
                st.session_state["match_id_atual"] = int(match_id)
                st.session_state.pop("historico_agente", None)
            except Exception as err:
                st.error(f"Erro ao carregar partida: {err}")
                st.stop()

    df_eventos = st.session_state["df_eventos"]
    match_id_atual = st.session_state.get("match_id_atual", int(match_id))
    eventos = extrair_eventos_principais(df_eventos)
    times = eventos["times"]
    placar = eventos["placar"]

    # Placar principal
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
        col_r, col_n = st.columns(2)
        with col_r:
            st.subheader("Resumo da Partida")
            st.info(sumarizar_partida(eventos))
        with col_n:
            st.subheader(f"Narração ({estilo.capitalize()})")
            st.success(narrar_partida(eventos, estilo=estilo))

        st.subheader("⏱️ Momentos Importantes")
        momentos = []
        for g in eventos["gols"]:
            momentos.append({"Minuto": g["minuto"], "Tipo": "⚽ Gol", "Jogador": g["jogador"], "Time": g["time"]})
        for c in eventos["cartoes"]:
            momentos.append({"Minuto": c["minuto"], "Tipo": f"🟨 {c['cartao']}", "Jogador": c["jogador"], "Time": c["time"]})
        if momentos:
            df_momentos = pd.DataFrame(momentos).sort_values("Minuto")
            st.dataframe(df_momentos, use_container_width=True, hide_index=True)
        else:
            st.write("Nenhum momento importante registrado.")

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
        st.dataframe(df_filtrado[colunas_exibir].head(100), use_container_width=True, hide_index=True)

    with aba_perfil:
        jogadores = listar_jogadores_partida(df_eventos)
        if jogadores:
            col_sel, col_tipo_mapa = st.columns([2, 1])
            jogador_escolhido = col_sel.selectbox("Selecione um jogador", options=jogadores)
            tipo_mapa = col_tipo_mapa.selectbox("Eventos no campo", ["Shot", "Pass"])

            perfil = gerar_perfil_jogador(df_eventos, jogador_escolhido)
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Passes", perfil["passes"])
            m2.metric("Finalizações", perfil["finalizacoes"])
            m3.metric("Desarmes", perfil["desarmes"])
            m4.metric("Gols", perfil["gols"])
            m5.metric("Minutos", perfil["minutos_jogados"])

            col_graf, col_campo = st.columns(2)
            with col_graf:
                df_stats = pd.DataFrame({
                    "Estatística": ["Passes", "Finalizações", "Desarmes", "Gols"],
                    "Valor": [perfil["passes"], perfil["finalizacoes"], perfil["desarmes"], perfil["gols"]],
                })
                fig_bar = px.bar(df_stats, x="Estatística", y="Valor", color="Estatística", title=f"Estatísticas de {perfil['nome_jogador']}")
                st.plotly_chart(fig_bar, use_container_width=True)

            with col_campo:
                df_coords = obter_coordenadas_eventos(df_eventos, tipo=tipo_mapa, jogador=jogador_escolhido)
                fig_campo = desenhar_campo_plotly(df_coords, f"Mapa de {tipo_mapa} — {perfil['nome_jogador']}")
                st.plotly_chart(fig_campo, use_container_width=True)

    with aba_comparar:
        jogadores = listar_jogadores_partida(df_eventos)
        if len(jogadores) >= 2:
            c_a, c_b = st.columns(2)
            jog_a = c_a.selectbox("Jogador A", options=jogadores, index=0)
            jog_b = c_b.selectbox("Jogador B", options=jogadores, index=min(1, len(jogadores) - 1))

            comp = comparar_jogadores(df_eventos, jog_a, jog_b)
            pa, pb = comp["jogador_a"], comp["jogador_b"]

            df_comp = pd.DataFrame({
                "Estatística": ["Passes", "Finalizações", "Desarmes", "Gols", "Minutos"],
                pa["nome_jogador"]: [pa["passes"], pa["finalizacoes"], pa["desarmes"], pa["gols"], pa["minutos_jogados"]],
                pb["nome_jogador"]: [pb["passes"], pb["finalizacoes"], pb["desarmes"], pb["gols"], pb["minutos_jogados"]],
            })
            st.dataframe(df_comp, use_container_width=True, hide_index=True)

            df_melt = df_comp[df_comp["Estatística"] != "Minutos"].melt(
                id_vars="Estatística", var_name="Jogador", value_name="Quantidade"
            )
            fig_comp = px.bar(df_melt, x="Estatística", y="Quantidade", color="Jogador", barmode="group", title="Comparação Direta")
            st.plotly_chart(fig_comp, use_container_width=True)

    with aba_agente:
        st.subheader("🤖 Pergunte ao Agente ReAct (LangChain)")
        st.caption("Exemplos: 'Quem deu mais passes na partida?' | 'Qual jogador teve mais finalizações no primeiro tempo?'")

        pergunta = st.text_input("Digite sua pergunta sobre a partida:")
        if st.button("Perguntar ao Agente", type="primary") and pergunta.strip():
            with st.spinner("Agente analisando os dados da partida..."):
                resposta = perguntar_ao_agente(match_id_atual, pergunta)
                st.markdown("**Resposta do Agente:**")
                st.write(resposta)
else:
    st.info("Informe o ID da partida na barra lateral e clique em **Carregar Partida** para começar.")
