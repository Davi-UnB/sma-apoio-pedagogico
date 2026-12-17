"""
Etapa 2: divide cada documento em trechos com o HybridChunker do Docling.

O HybridChunker segue a estrutura do documento (seções e títulos) e respeita um
limite de tokens. Cada trecho já sai com as páginas e os títulos de onde veio.

API conferida no docling-core 2.101 (instalado pelo docling 2.140.0):
    HybridChunker(tokenizer=HuggingFaceTokenizer(...), merge_peers=...)
    chunker.chunk(dl_doc=doc) -> DocChunk(text, meta.headings, meta.doc_items)
    chunker.contextualize(chunk) -> títulos + texto
"""

import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from docling_core.transforms.chunker.hybrid_chunker import HybridChunker
from docling_core.transforms.chunker.tokenizer.huggingface import HuggingFaceTokenizer
from docling_core.types.doc import DoclingDocument
from transformers import AutoTokenizer

import config

SEPARADOR_SECAO = " › "


@dataclass
class Trecho:
    id: str
    texto: str               # o trecho em si: o que vai para o LLM
    texto_embedding: str     # títulos da seção + texto: o que vira vetor
    arquivo: str
    paginas: list[int]
    secao: str
    n_tokens: int
    embedding: list[float] | None = field(default=None, repr=False)


def criar_chunker() -> HybridChunker:
    tokenizador = HuggingFaceTokenizer(
        tokenizer=AutoTokenizer.from_pretrained(config.MODELO_EMBEDDING),
        max_tokens=config.MAX_TOKENS,
    )
    return HybridChunker(tokenizer=tokenizador, merge_peers=config.MERGE_PEERS)


def _prefixo_id(arquivo: str) -> str:
    """'cap 7.pdf' -> 'cap_7'. Mantém acentos e hanzi; troca só espaços."""
    return re.sub(r"\s+", "_", Path(arquivo).stem.strip())


def dividir(chunker: HybridChunker, arquivo: str, doc: DoclingDocument) -> list[Trecho]:
    """
    Gera os trechos de um documento com id estável: <arquivo>-p<página>-t<n>, em
    que n é a posição do trecho entre os que começam naquela página. Rodar de novo
    com a mesma configuração gera os mesmos ids, o que permite o upsert.
    """
    prefixo = _prefixo_id(arquivo)
    por_pagina: dict[int, int] = defaultdict(int)
    trechos = []

    for chunk in chunker.chunk(dl_doc=doc):
        paginas = sorted({prov.page_no
                          for item in chunk.meta.doc_items for prov in item.prov})
        primeira = paginas[0] if paginas else 0
        por_pagina[primeira] += 1

        contextualizado = chunker.contextualize(chunk=chunk)
        trechos.append(Trecho(
            id=f"{prefixo}-p{primeira}-t{por_pagina[primeira]}",
            texto=chunk.text,
            texto_embedding=contextualizado,
            arquivo=arquivo,
            paginas=paginas,
            secao=SEPARADOR_SECAO.join(chunk.meta.headings or []),
            n_tokens=chunker.tokenizer.count_tokens(contextualizado),
        ))
    return trechos
