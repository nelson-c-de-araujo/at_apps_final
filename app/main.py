from typing import Literal
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.statsbomb_service import (
    buscar_dados_partida,
    comparar_jogadores,
    extrair_eventos_principais,
    filtrar_eventos,
    gerar_perfil_jogador,
    listar_competicoes,
    listar_partidas,
)
from app.llm_service import sumarizar_partida, narrar_partida
from app.agent_service import perguntar_ao_agente

app = FastAPI(
    title="API de Análise de Partidas de Futebol",
    description="API com FastAPI, StatsBombPy e LLM para resumo, perfil de jogadores e narração.",
    version="0.1.0",
)


class MatchSummaryRequest(BaseModel):
    match_id: int = Field(..., description="ID da partida no StatsBomb", examples=[3869685])


class MatchSummaryResponse(BaseModel):
    match_id: int
    times: list[str]
    placar: dict[str, int]
    resumo: str


class PlayerProfileRequest(BaseModel):
    match_id: int = Field(..., description="ID da partida no StatsBomb", examples=[3869685])
    player_name: str = Field(..., description="Nome do jogador na partida", examples=["Lionel Andrés Messi Cuccittini"])


class PlayerProfileResponse(BaseModel):
    nome_jogador: str
    time: str
    passes: int
    finalizacoes: int
    desarmes: int
    gols: int
    minutos_jogados: int


class MatchNarrationRequest(BaseModel):
    match_id: int = Field(..., description="ID da partida no StatsBomb", examples=[3869685])
    estilo: Literal["formal", "humoristico", "tecnico"] = Field(
        default="formal",
        description="Estilo da narração: formal, humoristico ou tecnico",
    )


class MatchNarrationResponse(BaseModel):
    match_id: int
    estilo: str
    narracao: str


class MatchEventsRequest(BaseModel):
    match_id: int = Field(..., description="ID da partida no StatsBomb", examples=[3869685])
    tipo: str | None = Field(default=None, description="Tipo do evento (Goal, Card, Pass, Shot)")
    time: str | None = Field(default=None, description="Nome do time")
    periodo: int | None = Field(default=None, description="Período (1 = 1º tempo, 2 = 2º tempo)")


class ComparePlayersRequest(BaseModel):
    match_id: int = Field(..., description="ID da partida no StatsBomb", examples=[3869685])
    jogador_a: str = Field(..., description="Nome do primeiro jogador")
    jogador_b: str = Field(..., description="Nome do segundo jogador")


class AgentQuestionRequest(BaseModel):
    match_id: int = Field(..., description="ID da partida no StatsBomb", examples=[3869685])
    pergunta: str = Field(..., description="Pergunta sobre a partida", examples=["Quem deu mais passes na partida?"])
    historico: list[dict[str, str]] = Field(
        default_factory=list,
        description="Histórico opcional da conversa [{'role': 'user'|'assistant', 'content': '...'}]",
    )


class AgentQuestionResponse(BaseModel):
    match_id: int
    pergunta: str
    resposta: str


@app.get("/competitions")
def get_competitions():
    """Lista os campeonatos e temporadas disponíveis no StatsBomb."""
    return {"competicoes": listar_competicoes()}


@app.get("/matches/{competition_id}/{season_id}")
def get_matches(competition_id: int, season_id: int):
    """Lista as partidas de um campeonato e temporada com placar."""
    return {"partidas": listar_partidas(competition_id, season_id)}


@app.post("/match_summary", response_model=MatchSummaryResponse)
def match_summary(dados: MatchSummaryRequest):
    """Retorna a sumarização textual e o placar de uma partida."""
    try:
        df_eventos = buscar_dados_partida(dados.match_id)
        eventos_principais = extrair_eventos_principais(df_eventos)
        resumo = sumarizar_partida(eventos_principais)
        return MatchSummaryResponse(
            match_id=dados.match_id,
            times=eventos_principais["times"],
            placar=eventos_principais["placar"],
            resumo=resumo,
        )
    except ValueError as err:
        raise HTTPException(status_code=404, detail=str(err))
    except Exception as err:
        raise HTTPException(status_code=500, detail=f"Erro ao processar partida: {err}")


@app.post("/player_profile", response_model=PlayerProfileResponse)
def player_profile(dados: PlayerProfileRequest):
    """Retorna o perfil estatístico detalhado de um jogador na partida."""
    try:
        df_eventos = buscar_dados_partida(dados.match_id)
        perfil = gerar_perfil_jogador(df_eventos, dados.player_name)
        return PlayerProfileResponse(**perfil)
    except ValueError as err:
        raise HTTPException(status_code=404, detail=str(err))
    except Exception as err:
        raise HTTPException(status_code=500, detail=f"Erro ao gerar perfil: {err}")


@app.post("/match_narration", response_model=MatchNarrationResponse)
def match_narration(dados: MatchNarrationRequest):
    """Retorna uma narração personalizada da partida no estilo escolhido."""
    try:
        df_eventos = buscar_dados_partida(dados.match_id)
        eventos_principais = extrair_eventos_principais(df_eventos)
        narracao = narrar_partida(eventos_principais, estilo=dados.estilo)
        return MatchNarrationResponse(
            match_id=dados.match_id,
            estilo=dados.estilo,
            narracao=narracao,
        )
    except ValueError as err:
        raise HTTPException(status_code=404, detail=str(err))
    except Exception as err:
        raise HTTPException(status_code=500, detail=f"Erro ao gerar narração: {err}")


@app.post("/match_events")
def match_events(dados: MatchEventsRequest):
    """Retorna eventos filtrados da partida por tipo, time e período."""
    try:
        df_eventos = buscar_dados_partida(dados.match_id)
        df_filtrado = filtrar_eventos(
            df_eventos, tipo=dados.tipo, time=dados.time, periodo=dados.periodo
        )
        colunas = [c for c in ["minute", "period", "team", "player", "type", "shot_outcome"] if c in df_filtrado.columns]
        return {
            "match_id": dados.match_id,
            "total": len(df_filtrado),
            "eventos": df_filtrado[colunas].head(50).fillna("").to_dict(orient="records"),
        }
    except ValueError as err:
        raise HTTPException(status_code=404, detail=str(err))
    except Exception as err:
        raise HTTPException(status_code=500, detail=f"Erro ao filtrar eventos: {err}")


@app.post("/compare_players")
def compare_players(dados: ComparePlayersRequest):
    """Compara as estatísticas de dois jogadores na partida."""
    try:
        df_eventos = buscar_dados_partida(dados.match_id)
        return comparar_jogadores(df_eventos, dados.jogador_a, dados.jogador_b)
    except ValueError as err:
        raise HTTPException(status_code=404, detail=str(err))
    except Exception as err:
        raise HTTPException(status_code=500, detail=f"Erro ao comparar jogadores: {err}")


@app.post("/ask_agent", response_model=AgentQuestionResponse)
def ask_agent(dados: AgentQuestionRequest):
    """Responde perguntas sobre a partida usando o Agente ReAct com LangChain."""
    try:
        resposta = perguntar_ao_agente(dados.match_id, dados.pergunta, historico=dados.historico)
        return AgentQuestionResponse(
            match_id=dados.match_id,
            pergunta=dados.pergunta,
            resposta=resposta,
        )
    except ValueError as err:
        raise HTTPException(status_code=404, detail=str(err))
    except Exception as err:
        raise HTTPException(status_code=500, detail=f"Erro no agente: {err}")
