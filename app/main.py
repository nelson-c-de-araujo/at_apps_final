from typing import Literal
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.statsbomb_service import (
    buscar_dados_partida,
    extrair_eventos_principais,
    gerar_perfil_jogador,
)
from app.llm_service import sumarizar_partida, narrar_partida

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
