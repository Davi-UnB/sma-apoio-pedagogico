# Módulo de Ensino (Geração Pedagógica com LLM)

Este módulo implementa a metade de **geração** do pipeline híbrido (RAG + engenharia de prompts), consultada pelo `AgenteEnsino` no JADE após receber os trechos do `AgenteCurador`.

## Estrutura

```text
ensino/
├── config.py    # lê .env e escolhe automaticamente o provedor (Gemini ou OpenAI-compatible)
├── prompts.py   # prompt pedagógico com ancoragem nos trechos e citação de fontes
├── gerador.py   # usa google-genai (Interactions API) para Gemini 4 e httpx para Ollama/Groq/OpenAI
└── servidor.py  # API FastAPI na porta 8001 (GET /saude, POST /responder)
```

## Troca de provedor apenas pelo `.env`

Crie ou edite o arquivo `.env` na raiz do repositório (ignorado pelo git) e reinicie `python ensino/servidor.py`:

### Opção A — Google Gemini 4 Hydrogen (SDK oficial `google-genai`, Interactions API)
```env
LLM_MODEL=gemini-4-hydrogen
LLM_API_KEY=sua_chave_do_google_ai_studio
LLM_THINKING_LEVEL=low
```
*(Aceita `LLM_THINKING_LEVEL` em `low`, `medium`, `high` ou `xhigh`. Também lê `GEMINI_API_KEY` se preferir.)*

### Opção B — Ollama local (OpenAI-compatible)
```env
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_MODEL=qwen2.5:7b
LLM_API_KEY=ollama
```

### Opção C — Groq ou OpenAI (OpenAI-compatible)
```env
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=llama-3.3-70b-versatile
LLM_API_KEY=sua_chave_groq
```

*(Opcionalmente, defina `LLM_PROVIDER=gemini` ou `LLM_PROVIDER=openai` para forçar o protocolo; por padrão `LLM_PROVIDER=auto` detecta automaticamente pelo nome do modelo / URL.)*

## Como rodar

Com o `.venv` ativo:

```bash
python ensino/servidor.py
```

- Swagger / testes no navegador: `http://127.0.0.1:8001/docs`
- Healthcheck: `GET http://127.0.0.1:8001/saude`
- Geração: `POST http://127.0.0.1:8001/responder`
