# Análise de Partidas de Futebol

## Descrição do Projeto e Objetivo
Este projeto é uma aplicação de análise de partidas de futebol construída com dados abertos do **StatsBomb** (`statsbombpy`).

## Estrutura do Projeto
```text
at_apps_final/
├── app/
│   ├── __init__.py
│   ├── main.py                # API FastAPI (/match_summary, /player_profile, /match_narration, /match_events, /compare_players, /ask_agent)
│   ├── statsbomb_service.py   # Integração com StatsBombPy, filtros, comparação e coordenadas
│   ├── llm_service.py         # Sumarização e narração personalizada com LLM
│   ├── agent_service.py       # Agente ReAct com LangChain + Tools
│   └── streamlit_app.py       # Interface interativa em Streamlit com gráficos, campo e agente
├── .env.example               # Modelo de variáveis de ambiente
├── .gitignore
├── requirements.txt           # Dependências do projeto
└── README.md
```

## Como Configurar e Executar

### 1. Ativar o ambiente virtual e instalar dependências
No Windows (PowerShell):
```powershell
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configurar a chave do LLM
Abra o `.env` e preencha sua chave `GEMINI_API_KEY`:
```env
GEMINI_API_KEY=sua_chave_aqui
```

### 3. Executar a API FastAPI
```powershell
uvicorn app.main:app --reload
```
Acesse a documentação interativa em: `http://127.0.0.1:8000/docs`

### 4. Executar a interface Streamlit
Em outro terminal (com o `venv` ativado):
```powershell
streamlit run app/streamlit_app.py
```

---

## Exemplos de Entrada e Saída

### 1. `POST /match_summary`
**Entrada:**
```json
{
  "match_id": 3869685
}
```
**Saída:**
```json
{
  "match_id": 3869685,
  "times": ["Argentina", "France"],
  "placar": {
    "Argentina": 3,
    "France": 3
  },
  "resumo": "Argentina e France empataram em 3 a 3. Os destaques foram os gols de Lionel Messi e Kylian Mbappé..."
}
```

### 2. `POST /player_profile`
**Entrada:**
```json
{
  "match_id": 3869685,
  "player_name": "Lionel Andrés Messi Cuccittini"
}
```
**Saída:**
```json
{
  "nome_jogador": "Lionel Andrés Messi Cuccittini",
  "time": "Argentina",
  "passes": 60,
  "finalizacoes": 6,
  "desarmes": 1,
  "gols": 2,
  "minutos_jogados": 120
}
```

### 3. `POST /match_narration`
**Entrada:**
```json
{
  "match_id": 3869685,
  "estilo": "humoristico"
}
```
**Saída:**
```json
{
  "match_id": 3869685,
  "estilo": "humoristico",
  "narracao": "Olha só o que rolou nesse jogão! Argentina e França empataram em 3 a 3..."
}
```

### 4. `POST /match_events`
**Entrada:**
```json
{
  "match_id": 3869685,
  "tipo": "Goal",
  "periodo": 1
}
```

### 5. `POST /compare_players`
**Entrada:**
```json
{
  "match_id": 3869685,
  "jogador_a": "Lionel Andrés Messi Cuccittini",
  "jogador_b": "Kylian Mbappé Lottin"
}
```

### 6. `POST /ask_agent`
**Entrada:**
```json
{
  "match_id": 3869685,
  "pergunta": "Quem deu mais passes na partida?"
}
```
