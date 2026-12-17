"""
Cliente flexível de geração para o Módulo de Ensino.

Escolhe automaticamente o protocolo pelo .env:
    - Provedor "gemini" (ex.: gemini-4-hydrogen): usa o SDK oficial `google-genai`
      com a Interactions API (sem `temperature`/`top_p`/`top_k`, com `thinking_level`).
    - Provedor "openai" (Ollama, Groq, OpenAI, OpenRouter etc.): usa `httpx` sobre
      `POST {LLM_BASE_URL}/chat/completions`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import httpx

import config
from prompts import PROMPT_SISTEMA, montar_prompt_usuario

ThinkingLevel = Literal["low", "medium", "high", "xhigh"]


@dataclass
class RespostaLLM:
    resposta: str
    modelo: str
    provedor: str


def _gerar_gemini(
    pergunta: str,
    contexto: str,
    historico: str | None,
    modelo: str,
    thinking_level: str,
) -> RespostaLLM:
    from google import genai

    if not config.LLM_API_KEY:
        raise RuntimeError(
            "chave de API não configurada; defina LLM_API_KEY ou GEMINI_API_KEY no .env"
        )

    client = genai.Client(api_key=config.LLM_API_KEY)
    interaction = client.interactions.create(
        model=modelo,
        system_instruction=PROMPT_SISTEMA,
        input=montar_prompt_usuario(pergunta, contexto, historico),
        generation_config={"thinking_level": thinking_level},
        timeout=config.LLM_TIMEOUT_S,
    )
    texto = (interaction.output_text or "").strip()
    if not texto:
        raise RuntimeError("o modelo Gemini retornou uma resposta vazia")
    return RespostaLLM(resposta=texto, modelo=modelo, provedor="gemini")


def _gerar_openai_compat(
    pergunta: str,
    contexto: str,
    historico: str | None,
    modelo: str,
    temperatura: float,
) -> RespostaLLM:
    url = f"{config.LLM_BASE_URL}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if config.LLM_API_KEY:
        headers["Authorization"] = f"Bearer {config.LLM_API_KEY}"

    payload = {
        "model": modelo,
        "temperature": temperatura,
        "messages": [
            {"role": "system", "content": PROMPT_SISTEMA},
            {"role": "user", "content": montar_prompt_usuario(pergunta, contexto, historico)},
        ],
    }

    with httpx.Client(timeout=config.LLM_TIMEOUT_S) as client:
        resp = client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        dados = resp.json()

    escolhas = dados.get("choices") or []
    if not escolhas:
        raise RuntimeError(f"resposta inesperada do LLM (sem choices): {dados}")

    conteudo = (escolhas[0].get("message") or {}).get("content") or ""
    return RespostaLLM(
        resposta=conteudo.strip(),
        modelo=dados.get("model") or modelo,
        provedor="openai",
    )


def gerar_resposta(
    pergunta: str,
    contexto: str,
    historico: str | None = None,
    modelo: str | None = None,
    temperatura: float | None = None,
    thinking_level: ThinkingLevel | None = None,
) -> RespostaLLM:
    """Gera a orientação pedagógica roteando pelo provedor definido no .env."""
    modelo_usado = modelo or config.LLM_MODEL
    provedor = config.provedor_ativo(modelo_usado)

    if provedor == "gemini":
        nivel = thinking_level or config.LLM_THINKING_LEVEL
        return _gerar_gemini(pergunta, contexto, historico, modelo_usado, nivel)

    temp_usada = config.LLM_TEMPERATURE if temperatura is None else temperatura
    return _gerar_openai_compat(pergunta, contexto, historico, modelo_usado, temp_usada)
