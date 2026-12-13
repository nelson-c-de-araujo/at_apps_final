import warnings
import pandas as pd
from statsbombpy import sb

# Evita avisos de uso sem credenciais (dados abertos do StatsBomb)
warnings.filterwarnings("ignore")


def buscar_dados_partida(match_id: int) -> pd.DataFrame:
    """Busca os dados brutos de eventos de uma partida pelo ID usando StatsBombPy."""
    eventos = sb.events(match_id=match_id)
    if eventos is None or eventos.empty:
        raise ValueError(f"Nenhum evento encontrado para a partida {match_id}.")
    return eventos


def extrair_eventos_principais(df_eventos: pd.DataFrame) -> dict:
    """Identifica times, placar e eventos principais (gols, assistências, cartões)."""
    times = [t for t in df_eventos["team"].dropna().unique().tolist()]

    # Gols (finalizações com resultado 'Goal')
    gols = []
    if "shot_outcome" in df_eventos.columns:
        df_gols = df_eventos[df_eventos["shot_outcome"] == "Goal"]
        for _, row in df_gols.iterrows():
            gols.append({
                "minuto": int(row.get("minute", 0)),
                "jogador": row.get("player", "Desconhecido"),
                "time": row.get("team", "Desconhecido"),
            })

    # Assistências (passes que resultaram em gol)
    assistencias = []
    if "pass_goal_assist" in df_eventos.columns:
        df_assists = df_eventos[df_eventos["pass_goal_assist"] == True]
        for _, row in df_assists.iterrows():
            assistencias.append({
                "minuto": int(row.get("minute", 0)),
                "jogador": row.get("player", "Desconhecido"),
                "time": row.get("team", "Desconhecido"),
            })

    # Cartões (amarelos e vermelhos)
    cartoes = []
    for col in ("foul_committed_card", "bad_behaviour_card"):
        if col in df_eventos.columns:
            df_cards = df_eventos[df_eventos[col].notna()]
            for _, row in df_cards.iterrows():
                cartoes.append({
                    "minuto": int(row.get("minute", 0)),
                    "jogador": row.get("player", "Desconhecido"),
                    "time": row.get("team", "Desconhecido"),
                    "cartao": row.get(col),
                })

    # Placar simples por time
    placar = {time: 0 for time in times}
    for gol in gols:
        time_gol = gol["time"]
        if time_gol in placar:
            placar[time_gol] += 1

    return {
        "times": times,
        "placar": placar,
        "gols": gols,
        "assistencias": assistencias,
        "cartoes": cartoes,
    }


def gerar_perfil_jogador(df_eventos: pd.DataFrame, nome_jogador: str) -> dict:
    """Cria o perfil estatístico de um jogador específico na partida."""
    if "player" not in df_eventos.columns:
        raise ValueError("Coluna 'player' não encontrada nos eventos da partida.")

    df_jogador = df_eventos[
        df_eventos["player"].fillna("").str.lower() == nome_jogador.strip().lower()
    ]

    if df_jogador.empty:
        raise ValueError(f"Jogador '{nome_jogador}' não encontrado na partida.")

    nome_real = df_jogador["player"].dropna().iloc[0]
    time_jogador = (
        df_jogador["team"].dropna().iloc[0]
        if "team" in df_jogador.columns and not df_jogador["team"].dropna().empty
        else "Desconhecido"
    )

    passes = int((df_jogador["type"] == "Pass").sum())
    finalizacoes = int((df_jogador["type"] == "Shot").sum())

    # Desarmes: eventos de Duelo com tipo Tackle ou Ball Recovery
    desarmes = 0
    if "duel_type" in df_jogador.columns:
        desarmes = int((df_jogador["duel_type"] == "Tackle").sum())

    gols = 0
    if "shot_outcome" in df_jogador.columns:
        gols = int((df_jogador["shot_outcome"] == "Goal").sum())

    minuto_min = int(df_jogador["minute"].min()) if "minute" in df_jogador.columns else 0
    minuto_max = int(df_jogador["minute"].max()) if "minute" in df_jogador.columns else 0
    minutos_jogados = max(1, minuto_max - minuto_min)

    return {
        "nome_jogador": nome_real,
        "time": time_jogador,
        "passes": passes,
        "finalizacoes": finalizacoes,
        "desarmes": desarmes,
        "gols": gols,
        "minutos_jogados": minutos_jogados,
    }


def listar_jogadores_partida(df_eventos: pd.DataFrame) -> list[str]:
    """Lista todos os jogadores que participaram da partida em ordem alfabética."""
    if "player" not in df_eventos.columns:
        return []
    jogadores = df_eventos["player"].dropna().unique().tolist()
    return sorted(jogadores)
