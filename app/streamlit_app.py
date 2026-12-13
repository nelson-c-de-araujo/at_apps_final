import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# Garante que a pasta raiz esteja no sys.path ao rodar via `streamlit run app/streamlit_app.py`
RAIZ_PROJETO = Path(__file__).resolve().parent.parent
if str(RAIZ_PROJETO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROJETO))

from app.statsbomb_service import (
    buscar_dados_partida,
    extrair_eventos_principais,
    gerar_perfil_jogador,
    listar_jogadores_partida,
)
from app.llm_service import sumarizar_partida, narrar_partida

st.set_page_config(page_title="Análise de Partidas de Futebol", page_icon="⚽", layout="wide")
st.title("⚽ Análise de Partidas de Futebol")
st.caption("Etapa 1 — StatsBombPy + FastAPI + LLM + Streamlit")

with st.sidebar:
    st.header("Configuração da Partida")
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
    carregar = st.button("Carregar Partida", type="primary")

if carregar or "df_eventos" in st.session_state:
    if carregar:
        with st.spinner("Buscando dados da partida..."):
            try:
                st.session_state["df_eventos"] = buscar_dados_partida(int(match_id))
                st.session_state["match_id_atual"] = int(match_id)
            except Exception as err:
                st.error(f"Erro ao carregar partida: {err}")
                st.stop()

    df_eventos = st.session_state["df_eventos"]
    eventos = extrair_eventos_principais(df_eventos)

    # Placar
    times = eventos["times"]
    placar = eventos["placar"]
    if len(times) >= 2:
        col1, col2, col3 = st.columns([2, 1, 2])
        col1.metric(times[0], placar.get(times[0], 0))
        col2.markdown("<h2 style='text-align: center;'>x</h2>", unsafe_allow_html=True)
        col3.metric(times[1], placar.get(times[1], 0))

    # Resumo e Narração
    st.subheader("📝 Resumo da Partida")
    st.info(sumarizar_partida(eventos))

    st.subheader(f"🎙️ Narração ({estilo.capitalize()})")
    st.write(narrar_partida(eventos, estilo=estilo))

    # Eventos principais
    st.subheader("📌 Eventos Principais")
    tab_gols, tab_assists, tab_cartoes = st.tabs(["Gols", "Assistências", "Cartões"])
    with tab_gols:
        if eventos["gols"]:
            st.dataframe(pd.DataFrame(eventos["gols"]), use_container_width=True)
        else:
            st.write("Nenhum gol registrado.")
    with tab_assists:
        if eventos["assistencias"]:
            st.dataframe(pd.DataFrame(eventos["assistencias"]), use_container_width=True)
        else:
            st.write("Nenhuma assistência registrada.")
    with tab_cartoes:
        if eventos["cartoes"]:
            st.dataframe(pd.DataFrame(eventos["cartoes"]), use_container_width=True)
        else:
            st.write("Nenhum cartão registrado.")

    # Perfil de Jogador
    st.subheader("🏃 Perfil de Jogador")
    jogadores = listar_jogadores_partida(df_eventos)
    if jogadores:
        jogador_escolhido = st.selectbox("Selecione um jogador", options=jogadores)
        if jogador_escolhido:
            perfil = gerar_perfil_jogador(df_eventos, jogador_escolhido)
            c1, c2, c3, c4, c5 = st.columns(5)
            c1.metric("Passes", perfil["passes"])
            c2.metric("Finalizações", perfil["finalizacoes"])
            c3.metric("Desarmes", perfil["desarmes"])
            c4.metric("Gols", perfil["gols"])
            c5.metric("Minutos Jogados", perfil["minutos_jogados"])
    else:
        st.write("Nenhum jogador encontrado nesta partida.")
else:
    st.info("Informe o ID da partida na barra lateral e clique em **Carregar Partida**.")
