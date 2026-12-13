import os
import json
from dotenv import load_dotenv

load_dotenv()

ESTILOS_NARRACAO = {
    "formal": "Formal, técnico e objetivo, como um locutor esportivo tradicional.",
    "humoristico": "Humorístico, descontraído e criativo, com comentários leves e divertidos.",
    "tecnico": "Técnico, com análise tática e detalhada dos eventos da partida.",
}


def _chamar_llm(prompt: str) -> str | None:
    """Envia um prompt para o Gemini se GEMINI_API_KEY estiver configurada."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "sua_chave_aqui":
        return None

    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
        )
        return response.text.strip() if response.text else None
    except Exception:
        return None


def _resumo_fallback(eventos: dict) -> str:
    """Gera um resumo simples caso a chave do LLM não esteja configurada."""
    times = eventos.get("times", [])
    placar = eventos.get("placar", {})

    if len(times) >= 2:
        t1, t2 = times[0], times[1]
        g1, g2 = placar.get(t1, 0), placar.get(t2, 0)
        if g1 > g2:
            cabecalho = f"{t1} venceu {t2} por {g1} a {g2}."
        elif g2 > g1:
            cabecalho = f"{t2} venceu {t1} por {g2} a {g1}."
        else:
            cabecalho = f"{t1} e {t2} empataram em {g1} a {g1}."
    else:
        cabecalho = "Resumo dos eventos da partida."

    gols = eventos.get("gols", [])
    assists = eventos.get("assistencias", [])
    nomes_gols = [f"{g['jogador']} ({g['minuto']}')" for g in gols]
    nomes_assists = [f"{a['jogador']} ({a['minuto']}')" for a in assists]

    partes = [cabecalho]
    if nomes_gols:
        partes.append(f"Os destaques foram os gols de {', '.join(nomes_gols)}.")
    if nomes_assists:
        partes.append(f"Assistências registradas para {', '.join(nomes_assists)}.")

    return " ".join(partes)


def sumarizar_partida(eventos_principais: dict) -> str:
    """Transforma os eventos principais da partida em um texto descritivo."""
    dados_json = json.dumps(eventos_principais, ensure_ascii=False)
    prompt = (
        "Você é um comentarista esportivo. Com base nos eventos abaixo de uma partida "
        "de futebol, escreva um resumo curto, claro e amigável em português (2 a 4 frases).\n"
        "Exemplo de tom: 'O time A venceu o time B por 3 a 1. Os destaques foram os gols "
        "de João e Lucas, além de uma assistência de Ana.'\n\n"
        f"Eventos: {dados_json}"
    )

    resposta = _chamar_llm(prompt)
    if resposta:
        return resposta
    return _resumo_fallback(eventos_principais)


def narrar_partida(eventos_principais: dict, estilo: str = "formal") -> str:
    """Gera uma narrativa personalizada da partida de acordo com o estilo escolhido."""
    estilo_normalizado = estilo.strip().lower()
    descricao_estilo = ESTILOS_NARRACAO.get(
        estilo_normalizado, ESTILOS_NARRACAO["formal"]
    )
    dados_json = json.dumps(eventos_principais, ensure_ascii=False)

    prompt = (
        f"Você é um narrador de futebol. Narre os principais lances da partida abaixo "
        f"em português usando o seguinte estilo: {descricao_estilo}\n"
        "Seja envolvente e mantenha o texto em 1 ou 2 parágrafos.\n\n"
        f"Eventos: {dados_json}"
    )

    resposta = _chamar_llm(prompt)
    if resposta:
        return resposta

    resumo_base = _resumo_fallback(eventos_principais)
    if estilo_normalizado == "humoristico":
        return f"Olha só o que rolou nesse jogão! {resumo_base} Haja coração!"
    if estilo_normalizado == "tecnico":
        return f"Análise técnica dos eventos: {resumo_base}"
    return f"Narração oficial da partida: {resumo_base}"
