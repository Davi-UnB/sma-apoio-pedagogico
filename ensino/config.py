"""
Configuração do microsserviço de Ensino (geração pedagógica via LLM).

Lê variáveis de ambiente (e opcionalmente um arquivo .env na raiz do projeto ou em ensino/).
Para trocar de provedor ou modelo, basta editar o .env — nenhum código precisa mudar:

    # Google Gemini 4 Hydrogen (usa o SDK oficial google-genai / Interactions API)
    LLM_MODEL=gemini-4-hydrogen
    LLM_API_KEY=sua_chave_do_google_ai_studio
    LLM_THINKING_LEVEL=low

    # Ollama local (usa API compatível com OpenAI)
    LLM_BASE_URL=http://127.0.0.1:11434/v1
    LLM_MODEL=qwen2.5:7b
    LLM_API_KEY=ollama

    # Groq ou OpenAI (usa API compatível com OpenAI)
    LLM_BASE_URL=https://api.groq.com/openai/v1
    LLM_MODEL=llama-3.3-70b-versatile
    LLM_API_KEY=sua_chave_groq
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent

# Carrega .env da raiz e depois de ensino/ (sem sobrescrever variáveis já definidas no shell).
load_dotenv(RAIZ / ".env")
load_dotenv(AQUI / ".env")

LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "auto").strip().lower()
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
LLM_MODEL = os.environ.get("LLM_MODEL", "gemini-4-hydrogen")
LLM_API_KEY = os.environ.get("LLM_API_KEY") or os.environ.get("GEMINI_API_KEY", "")

# Gemini 4 usa thinking_level (low, medium, high, xhigh) e não usa temperature/top_p/top_k.
LLM_THINKING_LEVEL = os.environ.get("LLM_THINKING_LEVEL", "low").strip().lower()

# Usado apenas em provedores compatíveis com OpenAI (Ollama, Groq, OpenAI etc.).
LLM_TEMPERATURE = float(os.environ.get("LLM_TEMPERATURE", "0.2"))
LLM_TIMEOUT_S = float(os.environ.get("LLM_TIMEOUT_S", "90"))

ENSINO_HOST = os.environ.get("ENSINO_HOST", "127.0.0.1")
ENSINO_PORT = int(os.environ.get("ENSINO_PORT", "8001"))


def provedor_ativo(modelo: str | None = None) -> str:
    """Resolve se a chamada deve usar o SDK oficial do Gemini ou a API OpenAI-compatible."""
    if LLM_PROVIDER in ("gemini", "openai"):
        return LLM_PROVIDER
    nome = (modelo or LLM_MODEL).lower()
    if nome.startswith("gemini-") or "generativelanguage.googleapis.com" in LLM_BASE_URL.lower():
        return "gemini"
    return "openai"
