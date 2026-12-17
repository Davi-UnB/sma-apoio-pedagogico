"""
Etapa 4: guarda os trechos no PostgreSQL + pgvector.

Tudo que fala com o banco fica SÓ aqui: trocar de banco vetorial muda só este arquivo.

Esquema:
    bases    uma linha por configuração (modelo + chunking) que gerou vetores.
             Vetores de modelos diferentes não se misturam: cada trecho aponta
             para a base que o gerou, e a busca filtra por base.
    trechos  um trecho por linha, com chave (base_id, id). O id é estável
             (arquivo-página-posição), então reindexar ATUALIZA em vez de duplicar.

A coluna `embedding` não tem dimensão fixa para caber modelos diferentes na mesma
tabela; a dimensão de cada base fica em bases.dimensao. A coluna `busca_textual`
(full-text do Postgres) já deixa pronta a comparação com busca híbrida.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
import psycopg
from pgvector.psycopg import register_vector

if TYPE_CHECKING:
    from dividir import Trecho


@dataclass
class ResultadoBusca:
    id: str
    texto: str
    arquivo: str
    paginas: list[int]
    secao: str
    n_tokens: int
    pontuacao: float

    @property
    def fonte(self) -> str:
        pags = ", ".join(map(str, self.paginas)) if self.paginas else "?"
        return f"{self.arquivo} (p. {pags})"

ESQUEMA = """
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS bases (
    id            serial PRIMARY KEY,
    config        jsonb  NOT NULL UNIQUE,
    modelo        text   NOT NULL,
    dimensao      int    NOT NULL,
    criada_em     timestamptz NOT NULL DEFAULT now(),
    atualizada_em timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS trechos (
    base_id         int    NOT NULL REFERENCES bases (id) ON DELETE CASCADE,
    id              text   NOT NULL,
    texto           text   NOT NULL,
    texto_embedding text   NOT NULL,
    embedding       vector NOT NULL,
    arquivo         text   NOT NULL,
    paginas         int[]  NOT NULL,
    secao           text   NOT NULL,
    n_tokens        int    NOT NULL,
    busca_textual   tsvector GENERATED ALWAYS AS
                        (to_tsvector('simple', texto_embedding)) STORED,
    atualizado_em   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (base_id, id)
);

CREATE INDEX IF NOT EXISTS trechos_base_arquivo ON trechos (base_id, arquivo);
CREATE INDEX IF NOT EXISTS trechos_busca_textual ON trechos USING gin (busca_textual);
"""

UPSERT = """
INSERT INTO trechos (base_id, id, texto, texto_embedding, embedding,
                     arquivo, paginas, secao, n_tokens)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (base_id, id) DO UPDATE SET
    texto           = EXCLUDED.texto,
    texto_embedding = EXCLUDED.texto_embedding,
    embedding       = EXCLUDED.embedding,
    arquivo         = EXCLUDED.arquivo,
    paginas         = EXCLUDED.paginas,
    secao           = EXCLUDED.secao,
    n_tokens        = EXCLUDED.n_tokens,
    atualizado_em   = now()
"""


def conectar(url: str) -> psycopg.Connection:
    conn = psycopg.connect(url)
    with conn.transaction():
        conn.execute(ESQUEMA)
    register_vector(conn)
    return conn


def registrar_base(conn: psycopg.Connection, descricao: dict, dimensao: int) -> int:
    """Devolve o id da base com essa configuração, criando-a se for nova."""
    with conn.transaction():
        base_id, dim_salva = conn.execute(
            """
            INSERT INTO bases (config, modelo, dimensao) VALUES (%s, %s, %s)
            ON CONFLICT (config) DO UPDATE SET atualizada_em = now()
            RETURNING id, dimensao
            """,
            (json.dumps(descricao, sort_keys=True), descricao["modelo"], dimensao),
        ).fetchone()
    if dim_salva != dimensao:
        raise ValueError(f"base {base_id} tem dimensão {dim_salva}, modelo gerou {dimensao}")
    return base_id


def salvar_arquivo(conn: psycopg.Connection, base_id: int, arquivo: str,
                   trechos: list[Trecho]) -> int:
    """
    Faz o upsert dos trechos de um arquivo e remove os que sumiram (por exemplo,
    se o PDF mudou e agora gera menos trechos). Tudo numa transação: ou o arquivo
    inteiro é atualizado, ou nada muda. Devolve quantos trechos antigos saíram.
    """
    with conn.transaction():
        with conn.cursor() as cur:
            cur.executemany(UPSERT, [
                (base_id, t.id, t.texto, t.texto_embedding, np.asarray(t.embedding),
                 t.arquivo, t.paginas, t.secao, t.n_tokens)
                for t in trechos
            ])
        removidos = conn.execute(
            "DELETE FROM trechos WHERE base_id = %s AND arquivo = %s AND NOT (id = ANY(%s))",
            (base_id, arquivo, [t.id for t in trechos]),
        ).rowcount
    return removidos


def contar_por_arquivo(conn: psycopg.Connection, base_id: int) -> dict[str, int]:
    linhas = conn.execute(
        "SELECT arquivo, count(*) FROM trechos WHERE base_id = %s GROUP BY arquivo ORDER BY arquivo",
        (base_id,),
    ).fetchall()
    return dict(linhas)


def obter_base(conn: psycopg.Connection, descricao: dict) -> int:
    """Devolve o id da base já indexada para essa configuração."""
    linha = conn.execute(
        "SELECT id FROM bases WHERE config = %s::jsonb",
        (json.dumps(descricao, sort_keys=True),),
    ).fetchone()
    if not linha:
        raise LookupError(
            f"nenhuma base encontrada para {descricao}; rode antes indexacao/indexar.py"
        )
    return linha[0]


def buscar_denso(
    conn: psycopg.Connection,
    base_id: int,
    vetor: list[float],
    k: int = 5,
    arquivo: str | None = None,
) -> list[ResultadoBusca]:
    """Busca semântica pelos k trechos mais próximos pela similaridade de cosseno."""
    v = np.asarray(vetor, dtype=np.float32)
    linhas = conn.execute(
        """
        SELECT id, texto, arquivo, paginas, secao, n_tokens,
               1 - (embedding <=> %s) AS similaridade
        FROM trechos
        WHERE base_id = %s
          AND (%s::text IS NULL OR arquivo = %s)
        ORDER BY embedding <=> %s
        LIMIT %s
        """,
        (v, base_id, arquivo, arquivo, v, k),
    ).fetchall()
    return [ResultadoBusca(*linha) for linha in linhas]


def buscar_textual(
    conn: psycopg.Connection,
    base_id: int,
    pergunta: str,
    k: int = 5,
    arquivo: str | None = None,
) -> list[ResultadoBusca]:
    """Busca lexical (full-text) combinando os termos da pergunta com OR."""
    linhas = conn.execute(
        """
        WITH q AS (
            SELECT replace(plainto_tsquery('simple', %s)::text, ' & ', ' | ')::tsquery AS query
        )
        SELECT t.id, t.texto, t.arquivo, t.paginas, t.secao, t.n_tokens,
               ts_rank_cd(t.busca_textual, q.query)::float8 AS relevancia
        FROM trechos t, q
        WHERE t.base_id = %s
          AND (%s::text IS NULL OR t.arquivo = %s)
          AND q.query <> ''::tsquery
          AND t.busca_textual @@ q.query
        ORDER BY relevancia DESC, t.id
        LIMIT %s
        """,
        (pergunta, base_id, arquivo, arquivo, k),
    ).fetchall()
    return [ResultadoBusca(*linha) for linha in linhas]
