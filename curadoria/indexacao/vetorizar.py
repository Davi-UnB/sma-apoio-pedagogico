"""
Etapa 3: gera os embeddings dos trechos.

O vetor é gerado a partir do texto com os títulos da seção na frente
(Trecho.texto_embedding): "a rotação é feita em O(1)" fica muito mais buscável
como "Árvores AVL › Balanceamento\na rotação é feita em O(1)".

Os vetores são normalizados (norma 1), então similaridade de cosseno e produto
interno dão a mesma ordem na busca.
"""

from sentence_transformers import SentenceTransformer

import config
from dividir import Trecho


def carregar_modelo() -> SentenceTransformer:
    return SentenceTransformer(config.MODELO_EMBEDDING, device=config.DISPOSITIVO)


def dimensao(modelo: SentenceTransformer) -> int:
    return modelo.get_embedding_dimension()


def vetorizar(modelo: SentenceTransformer, trechos: list[Trecho]) -> None:
    """Preenche Trecho.embedding de cada trecho."""
    if not trechos:
        return
    vetores = modelo.encode(
        [t.texto_embedding for t in trechos],
        batch_size=config.LOTE_EMBEDDING,
        normalize_embeddings=True,
        show_progress_bar=len(trechos) > config.LOTE_EMBEDDING,
    )
    for trecho, vetor in zip(trechos, vetores):
        trecho.embedding = vetor.tolist()
