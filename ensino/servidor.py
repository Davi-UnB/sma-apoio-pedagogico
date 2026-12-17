"""
Serviço HTTP do Módulo de Ensino (geração pedagógica via LLM).

Chamado pelo AgenteEnsino (JADE) após receber os trechos do AgenteCurador.
Mantém a separação de responsabilidades da arquitetura:
    - curadoria/ (porta 8000): recuperação factual (RAG — retriever)
    - ensino/    (porta 8001): geração pedagógica (RAG — generator + prompts)

Uso (de qualquer pasta):
    python ensino/servidor.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))

import config  # noqa: E402
from gerador import ThinkingLevel, gerar_resposta  # noqa: E402

app = FastAPI(
    title="Serviço de Ensino — SMA de Apoio Pedagógico",
    description="API de geração pedagógica (Gemini Interactions API ou OpenAI-compatible via .env).",
    version="0.2.0",
)


class RequisicaoResposta(BaseModel):
    pergunta: str = Field(..., min_length=1, description="Pergunta original do estudante")
    contexto: str = Field("", description="Trechos recuperados pelo Agente Curador")
    historico: str | None = Field(None, description="Histórico recente do estudante (opcional)")
    modelo: str | None = Field(None, description="Sobrescreve LLM_MODEL para experimentos")
    thinking_level: ThinkingLevel | None = Field(
        None, description="Nível de pensamento do Gemini 4 (low, medium, high, xhigh)"
    )
    temperatura: float | None = Field(
        None, ge=0.0, le=2.0, description="Usado apenas em provedores OpenAI-compatible"
    )


class RespostaEnsino(BaseModel):
    resposta: str
    modelo: str
    provedor: str
    tempo_ms: float


@app.get("/saude")
def saude() -> dict:
    provedor = config.provedor_ativo()
    info = {
        "status": "ok",
        "provedor": provedor,
        "modelo": config.LLM_MODEL,
    }
    if provedor == "gemini":
        info["thinking_level"] = config.LLM_THINKING_LEVEL
    else:
        info["base_url"] = config.LLM_BASE_URL
    return info


@app.post("/responder", response_model=RespostaEnsino)
def responder(req: RequisicaoResposta, request: Request):
    inicio = time.perf_counter()
    try:
        resultado = gerar_resposta(
            pergunta=req.pergunta,
            contexto=req.contexto,
            historico=req.historico,
            modelo=req.modelo,
            temperatura=req.temperatura,
            thinking_level=req.thinking_level,
        )
    except httpx.ConnectError as e:
        raise HTTPException(
            status_code=503,
            detail=f"não foi possível conectar ao provedor LLM em {config.LLM_BASE_URL}: {e}",
        ) from e
    except httpx.HTTPStatusError as e:
        raise HTTPException(
            status_code=502,
            detail=f"provedor LLM retornou HTTP {e.response.status_code}: {e.response.text[:300]}",
        ) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"erro na geração: {e}") from e

    tempo_ms = round((time.perf_counter() - inicio) * 1000, 1)

    accept = request.headers.get("accept", "")
    if "text/plain" in accept and "application/json" not in accept:
        return PlainTextResponse(resultado.resposta)

    return RespostaEnsino(
        resposta=resultado.resposta,
        modelo=resultado.modelo,
        provedor=resultado.provedor,
        tempo_ms=tempo_ms,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=config.ENSINO_HOST, port=config.ENSINO_PORT)
