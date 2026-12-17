"""
Serviço HTTP da Curadoria (ADR 0002).

Expõe a busca vetorial/textual/híbrida via REST/JSON para o AgenteCurador (JADE)
e para testes interativos em /docs.

Uso (de qualquer pasta):
    python curadoria/api/servidor.py
    # ou:
    uvicorn servidor:app --app-dir curadoria/api --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import dataclasses
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

AQUI = Path(__file__).resolve().parent
DIR_BUSCA = AQUI.parent / "busca"
DIR_INDEXACAO = AQUI.parent / "indexacao"
for pasta in (DIR_BUSCA, DIR_INDEXACAO):
    if str(pasta) not in sys.path:
        sys.path.insert(0, str(pasta))

import config  # noqa: E402
from recuperador import ModoBusca, Recuperador, ResultadoBusca, TOP_K_PADRAO  # noqa: E402

recuperador = Recuperador()


@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI):
    # Aquece o modelo de embedding uma única vez ao subir o servidor.
    recuperador.aquecer()
    yield


app = FastAPI(
    title="Serviço de Curadoria — SMA de Apoio Pedagógico",
    description="API de recuperação (RAG) consultada pelo Agente Curador no JADE.",
    version="0.1.0",
    lifespan=ciclo_de_vida,
)


class RequisicaoBusca(BaseModel):
    pergunta: str = Field(..., min_length=1, description="Pergunta do estudante")
    k: int = Field(TOP_K_PADRAO, ge=1, le=20, description="Quantidade de trechos retornados")
    modo: ModoBusca = Field("densa", description="Modo de busca: densa, textual ou hibrida")
    arquivo: str | None = Field(None, description="Filtro opcional pelo nome exato do PDF")


class TrechoResposta(BaseModel):
    id: str
    texto: str
    arquivo: str
    paginas: list[int]
    secao: str
    n_tokens: int
    pontuacao: float
    fonte: str


class RespostaBusca(BaseModel):
    pergunta: str
    modo: ModoBusca
    tempo_ms: float
    resultados: list[TrechoResposta]


def formatar_para_agente(resultados: list[ResultadoBusca]) -> str:
    """Formata os trechos e fontes em texto legível para o ACLMessage.INFORM."""
    if not resultados:
        return "Nenhum trecho relevante encontrado nos materiais indexados."
    blocos = []
    for pos, r in enumerate(resultados, start=1):
        cabecalho = f"[{pos}] Fonte: {r.fonte}"
        if r.secao:
            cabecalho += f" | Seção: {r.secao}"
        blocos.append(f"{cabecalho}\n{r.texto}")
    return "\n\n".join(blocos)


@app.get("/saude")
def saude() -> dict:
    return {"status": "ok", "modelo": config.MODELO_EMBEDDING}


@app.post("/busca", response_model=RespostaBusca)
def buscar(req: RequisicaoBusca, request: Request):
    inicio = time.perf_counter()
    try:
        resultados = recuperador.buscar(
            req.pergunta,
            k=req.k,
            modo=req.modo,
            arquivo=req.arquivo,
        )
    except LookupError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"erro na busca: {e}") from e

    tempo_ms = round((time.perf_counter() - inicio) * 1000, 1)

    # Negociação de conteúdo HTTP: se o cliente (ex.: AgenteCurador em Java 8)
    # pedir text/plain, devolve os trechos já formatados com suas fontes.
    accept = request.headers.get("accept", "")
    if "text/plain" in accept and "application/json" not in accept:
        return PlainTextResponse(formatar_para_agente(resultados))

    return RespostaBusca(
        pergunta=req.pergunta,
        modo=req.modo,
        tempo_ms=tempo_ms,
        resultados=[
            TrechoResposta(**dataclasses.asdict(r), fonte=r.fonte)
            for r in resultados
        ],
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
