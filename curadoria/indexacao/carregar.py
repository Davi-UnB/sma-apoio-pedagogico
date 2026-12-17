"""Etapa 1: lê os JSON do DoclingDocument gerados pelo extrator."""

from collections.abc import Iterator
from pathlib import Path

from docling_core.types.doc import DoclingDocument


def nome_original(doc: DoclingDocument, json_path: Path) -> str:
    """Nome do PDF de origem, usado na citação da fonte."""
    if doc.origin and doc.origin.filename:
        return doc.origin.filename
    return json_path.with_suffix(".pdf").name


def carregar(diretorio: Path) -> Iterator[tuple[str, DoclingDocument]]:
    """Gera (nome do PDF, documento) para cada .json da pasta, em ordem alfabética."""
    arquivos = sorted(diretorio.glob("*.json"))
    if not arquivos:
        raise FileNotFoundError(
            f"nenhum .json em {diretorio}; rode antes extracao/extrator_pdf.py"
        )
    for json_path in arquivos:
        doc = DoclingDocument.load_from_json(json_path)
        yield nome_original(doc, json_path), doc
