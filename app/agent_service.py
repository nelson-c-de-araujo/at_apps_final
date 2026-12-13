import json
import os
from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.prebuilt import create_react_agent

from app.statsbomb_service import (
    buscar_dados_partida,
    comparar_jogadores,
    filtrar_eventos,
    ranking_estatistica,
)

load_dotenv()


def criar_ferramentas_partida(match_id: int):
    """Cria as ferramentas do agente ReAct vinculadas a uma partida específica."""
    df_eventos = buscar_dados_partida(match_id)

    @tool
    def consultar_eventos_partida(tipo: str = "Goal", time: str = "", periodo: int = 0) -> str:
        """Consulta eventos específicos da partida.
        Args:
            tipo: Tipo do evento ('Goal', 'Card', 'Pass', 'Shot').
            time: Nome do time (opcional, deixe vazio para todos).
            periodo: 1 para 1º tempo, 2 para 2º tempo, 0 para toda a partida.
        """
        df_filtrado = filtrar_eventos(
            df_eventos,
            tipo=tipo or None,
            time=time or None,
            periodo=periodo if periodo > 0 else None,
        )
        if df_filtrado.empty:
            return "Nenhum evento encontrado com esses filtros."

        colunas = [c for c in ["minute", "period", "team", "player", "type", "shot_outcome"] if c in df_filtrado.columns]
        registros = df_filtrado[colunas].head(25).fillna("").to_dict(orient="records")
        return json.dumps(registros, ensure_ascii=False, allow_nan=False)

    @tool
    def comparar_dois_jogadores(jogador_a: str, jogador_b: str) -> str:
        """Compara estatísticas (passes, finalizações, desarmes, gols, minutos) entre dois jogadores."""
        try:
            resultado = comparar_jogadores(df_eventos, jogador_a, jogador_b)
            return json.dumps(resultado, ensure_ascii=False)
        except ValueError as err:
            return str(err)

    @tool
    def consultar_ranking_jogadores(estatistica: str = "passes", periodo: int = 0, top_n: int = 5) -> str:
        """Retorna os melhores jogadores em uma estatística ('passes', 'finalizacoes', 'gols', 'desarmes').
        Args:
            estatistica: 'passes', 'finalizacoes', 'gols' ou 'desarmes'.
            periodo: 1 para 1º tempo, 2 para 2º tempo, 0 para partida inteira.
            top_n: Quantidade de jogadores no ranking.
        """
        try:
            ranking = ranking_estatistica(
                df_eventos,
                estatistica=estatistica,
                periodo=periodo if periodo > 0 else None,
                top_n=top_n,
            )
            return json.dumps(ranking, ensure_ascii=False)
        except ValueError as err:
            return str(err)

    return [consultar_eventos_partida, comparar_dois_jogadores, consultar_ranking_jogadores]


def perguntar_ao_agente(
    match_id: int,
    pergunta: str,
    historico: list[dict[str, str]] | None = None,
) -> str:
    """Executa o agente ReAct com LangChain para responder perguntas sobre a partida."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "sua_chave_aqui":
        return "Configure a variável GEMINI_API_KEY no arquivo .env para usar o Agente ReAct."

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        google_api_key=api_key,
        temperature=0,
    )
    tools = criar_ferramentas_partida(match_id)
    agente = create_react_agent(llm, tools)

    mensagem_sistema = (
        "Você é um analista de futebol. Responda sempre em português de forma clara e objetiva, "
        "usando as ferramentas disponíveis para consultar os dados reais da partida."
    )
    mensagens_entrada = [("system", mensagem_sistema)]
    if historico:
        for item in historico:
            role = item.get("role", "user")
            content = item.get("content", "")
            if content:
                mensagens_entrada.append((role, content))
    mensagens_entrada.append(("user", pergunta))

    resultado = agente.invoke({"messages": mensagens_entrada})

    mensagens = resultado.get("messages", [])
    if mensagens:
        conteudo = mensagens[-1].content
        if isinstance(conteudo, list):
            partes = [
                bloco.get("text", "")
                for bloco in conteudo
                if isinstance(bloco, dict) and bloco.get("type") == "text"
            ]
            texto = "\n".join(p for p in partes if p).strip()
            if texto:
                return texto
        return str(conteudo)
    return "Não foi possível gerar uma resposta."
