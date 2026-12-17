"""
Recuperação de trechos na base vetorial (metade do RAG sob responsabilidade do Agente Curador).

Suporta três modos para permitir experimentos comparativos na pesquisa:
    - "densa"   (baseline): busca semântica por similaridade de cosseno (embeddings);
    - "textual": busca lexical por palavras-chave (tsvector do PostgreSQL);
    - "hibrida": combina as listas densa e textual via Reciprocal Rank Fusion (RRF).

Mantém o modelo de embedding carregado em memória na instância de `Recuperador`
para atender múltiplas perguntas rapidamente (modo interativo, avaliação e API HTTP).
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path
from typing import Literal

AQUI = Path(__file__).resolve().parent
DIR_INDEXACAO = AQUI.parent / "indexacao"
if str(DIR_INDEXACAO) not in sys.path:
    sys.path.insert(0, str(DIR_INDEXACAO))

import armazenar  # noqa: E402
import config  # noqa: E402
from armazenar import ResultadoBusca  # noqa: E402

ModoBusca = Literal["densa", "textual", "hibrida"]
MODOS_VALIDOS = ("densa", "textual", "hibrida")

TOP_K_PADRAO = 3
RRF_K = 60               # constante clássica do RRF (Cormack et al., 2009)
MIN_CANDIDATOS_RRF = 20  # mínimo de candidatos buscados em cada lista antes da fusão


def fundir_rrf(
    listas: list[list[ResultadoBusca]],
    k: int,
    rrf_k: int = RRF_K,
) -> list[ResultadoBusca]:
    """
    Combina duas ou mais listas ranqueadas usando Reciprocal Rank Fusion (RRF):
        score(d) = soma(1 / (rrf_k + posicao))
    Usa apenas a posição (1, 2, 3...) em cada lista, evitando o problema de
    escalas incompatíveis entre similaridade de cosseno e relevância textual.
    """
    pontuacoes: dict[str, float] = {}
    exemplares: dict[str, ResultadoBusca] = {}

    for lista in listas:
        for posicao, item in enumerate(lista, start=1):
            pontuacoes[item.id] = pontuacoes.get(item.id, 0.0) + 1.0 / (rrf_k + posicao)
            if item.id not in exemplares:
                exemplares[item.id] = item

    ordenados = sorted(pontuacoes.items(), key=lambda par: (-par[1], par[0]))
    return [
        replace(exemplares[trecho_id], pontuacao=score)
        for trecho_id, score in ordenados[:k]
    ]


class Recuperador:
    """Executa buscas na base indexada correspondente à configuração atual."""

    def __init__(
        self,
        database_url: str | None = None,
        descricao_base: dict | None = None,
    ) -> None:
        self.database_url = database_url or config.DATABASE_URL
        self.descricao_base = descricao_base or config.descricao_base()
        self._modelo = None

    def _obter_modelo(self):
        if self._modelo is None:
            from vetorizar import carregar_modelo
            self._modelo = carregar_modelo()
        return self._modelo

    def aquecer(self) -> None:
        """Carrega antecipadamente o modelo de embedding na memória."""
        self._obter_modelo()

    def buscar(
        self,
        pergunta: str,
        k: int = TOP_K_PADRAO,
        modo: ModoBusca = "densa",
        arquivo: str | None = None,
    ) -> list[ResultadoBusca]:
        """
        Devolve os k trechos mais relevantes para a pergunta, com texto e fonte.
        """
        texto_pergunta = pergunta.strip()
        if not texto_pergunta:
            return []
        if k < 1:
            raise ValueError(f"k deve ser >= 1, recebido {k}")
        if modo not in MODOS_VALIDOS:
            raise ValueError(f"modo inválido {modo!r}; escolha entre {MODOS_VALIDOS}")

        vetor: list[float] | None = None
        if modo in ("densa", "hibrida"):
            from vetorizar import vetorizar_consulta
            vetor = vetorizar_consulta(self._obter_modelo(), texto_pergunta)

        with armazenar.conectar(self.database_url) as conn:
            base_id = armazenar.obter_base(conn, self.descricao_base)

            if modo == "densa":
                assert vetor is not None
                return armazenar.buscar_denso(conn, base_id, vetor, k=k, arquivo=arquivo)

            if modo == "textual":
                return armazenar.buscar_textual(
                    conn, base_id, texto_pergunta, k=k, arquivo=arquivo
                )

            # modo == "hibrida"
            assert vetor is not None
            n_candidatos = max(k * 4, MIN_CANDIDATOS_RRF)
            densos = armazenar.buscar_denso(
                conn, base_id, vetor, k=n_candidatos, arquivo=arquivo
            )
            textuais = armazenar.buscar_textual(
                conn, base_id, texto_pergunta, k=n_candidatos, arquivo=arquivo
            )
            return fundir_rrf([densos, textuais], k=k)
