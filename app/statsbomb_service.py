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


def filtrar_eventos(
    df_eventos: pd.DataFrame,
    tipo: str | None = None,
    time: str | None = None,
    periodo: int | None = None,
) -> pd.DataFrame:
    """Filtra eventos da partida por tipo ('Goal', 'Card', 'Pass', 'Shot', etc.), time e período."""
    df = df_eventos.copy()

    if time and "team" in df.columns:
        df = df[df["team"].fillna("").str.lower() == time.strip().lower()]

    if periodo is not None and "period" in df.columns:
        df = df[df["period"] == periodo]

    if tipo:
        tipo_norm = tipo.strip().lower()
        if tipo_norm in ("goal", "gol", "gols") and "shot_outcome" in df.columns:
            df = df[df["shot_outcome"] == "Goal"]
        elif tipo_norm in ("card", "cartao", "cartão", "cartoes", "cartões"):
            cond = pd.Series(False, index=df.index)
            for col in ("foul_committed_card", "bad_behaviour_card"):
                if col in df.columns:
                    cond = cond | df[col].notna()
            df = df[cond]
        elif "type" in df.columns:
            df = df[df["type"].fillna("").str.lower() == tipo_norm]

    return df


def comparar_jogadores(df_eventos: pd.DataFrame, jogador_a: str, jogador_b: str) -> dict:
    """Compara as estatísticas de dois jogadores na partida."""
    perfil_a = gerar_perfil_jogador(df_eventos, jogador_a)
    perfil_b = gerar_perfil_jogador(df_eventos, jogador_b)
    return {
        "jogador_a": perfil_a,
        "jogador_b": perfil_b,
    }


def ranking_estatistica(
    df_eventos: pd.DataFrame,
    estatistica: str = "passes",
    periodo: int | None = None,
    top_n: int = 5,
) -> list[dict]:
    """Retorna os top_n jogadores em uma estatística (passes, finalizacoes, gols, desarmes)."""
    df = df_eventos.copy()
    if periodo is not None and "period" in df.columns:
        df = df[df["period"] == periodo]

    stat = estatistica.strip().lower()
    if stat in ("passes", "pass"):
        df_stat = df[df["type"] == "Pass"]
    elif stat in ("finalizacoes", "finalizações", "shots", "shot"):
        df_stat = df[df["type"] == "Shot"]
    elif stat in ("gols", "goals", "goal") and "shot_outcome" in df.columns:
        df_stat = df[df["shot_outcome"] == "Goal"]
    elif stat in ("desarmes", "tackles", "tackle") and "duel_type" in df.columns:
        df_stat = df[df["duel_type"] == "Tackle"]
    else:
        raise ValueError("Estatística inválida. Use: passes, finalizacoes, gols ou desarmes.")

    if df_stat.empty or "player" not in df_stat.columns:
        return []

    contagem = df_stat["player"].dropna().value_counts().head(top_n)
    return [{"jogador": nome, "quantidade": int(qtd)} for nome, qtd in contagem.items()]


def obter_coordenadas_eventos(
    df_eventos: pd.DataFrame,
    tipo: str = "Shot",
    jogador: str | None = None,
) -> pd.DataFrame:
    """Extrai coordenadas (x, y) de eventos para plotagem no campo (120x80)."""
    df = filtrar_eventos(df_eventos, tipo=tipo)
    if jogador and "player" in df.columns:
        df = df[df["player"].fillna("").str.lower() == jogador.strip().lower()]

    if "location" not in df.columns or df.empty:
        return pd.DataFrame(columns=["x", "y", "minute", "player", "team", "type"])

    df_loc = df[df["location"].apply(lambda v: isinstance(v, (list, tuple)) and len(v) >= 2)].copy()
    if df_loc.empty:
        return pd.DataFrame(columns=["x", "y", "minute", "player", "team", "type"])

    df_loc["x"] = df_loc["location"].apply(lambda v: float(v[0]))
    df_loc["y"] = df_loc["location"].apply(lambda v: float(v[1]))
    colunas = [c for c in ["x", "y", "minute", "player", "team", "type", "shot_outcome"] if c in df_loc.columns]
    return df_loc[colunas]
