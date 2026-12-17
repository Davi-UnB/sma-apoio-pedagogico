"""
Configuração da indexação. Cada experimento é trocar um valor aqui e rodar de novo:
o modelo e o chunking identificam a "base" no banco, então bases geradas com
configurações diferentes ficam separadas e nunca se misturam.
"""

import os
from pathlib import Path

AQUI = Path(__file__).resolve().parent

# ---- Entrada: JSON do DoclingDocument gerados por extracao/extrator_pdf.py
DIR_JSON = AQUI.parent / "extracao" / "saidas"

# ---- Embedding
MODELO_EMBEDDING = "BAAI/bge-m3"  # baseline; multilíngue (pt, en, zh), 1024 dimensões
LOTE_EMBEDDING = 16                # trechos por lote no encode
DISPOSITIVO = None                 # None = automático (mps no Mac, cuda, ou cpu)

# ---- Chunking (HybridChunker do Docling)
# O limite é contado com o tokenizador do próprio modelo de embedding e inclui os
# títulos da seção que o contextualize() põe na frente do texto.
MAX_TOKENS = 512
MERGE_PEERS = True  # junta trechos pequenos vizinhos da mesma seção
CHUNKER = "hybrid"

# ---- Banco (PostgreSQL + pgvector)
DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://pibic:pibic@localhost:5432/pibic"
)

# ---- Conferências (indexar.py)
AMOSTRAS = 5               # trechos sorteados para leitura
SEMENTE = 42               # sorteio reprodutível
MIN_TRECHOS_ARQUIVO = 1    # abaixo disso o arquivo é sinalizado
MAX_TRECHOS_ARQUIVO = 500  # acima disso o arquivo é sinalizado
TRECHO_MINUSCULO = 20      # tokens; trechos menores são contados como suspeitos


def descricao_base() -> dict:
    """O que identifica a base no banco: tudo que muda os vetores ou os trechos."""
    return {
        "modelo": MODELO_EMBEDDING,
        "chunker": CHUNKER,
        "max_tokens": MAX_TOKENS,
        "merge_peers": MERGE_PEERS,
    }
