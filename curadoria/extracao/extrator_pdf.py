"""
Extrator de PDFs com o Docling.

Para cada PDF da pasta de materiais, gera em saidas/:

- <nome>.json        DoclingDocument sem perdas: página, títulos e posição de
                     cada item. É a entrada da indexação (curadoria/indexacao/).
- <nome>.md          o mesmo conteúdo em Markdown, só para conferir a extração
                     com os olhos. O Markdown perde a página de cada trecho, por
                     isso não é usado na indexação.
- <nome>_artifacts/  figuras recortadas, referenciadas pelos dois arquivos.

Uso (de qualquer pasta):
    python extrator_pdf.py            # processa só os PDFs ainda sem .json
    python extrator_pdf.py --forcar   # reprocessa todos
    python extrator_pdf.py --ocr      # habilita OCR (para PDFs escaneados)
"""

import argparse
import time
from pathlib import Path

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling_core.types.doc import DocItemLabel, DoclingDocument, ImageRefMode

# Caminhos relativos ao próprio script, não à pasta de onde ele é chamado.
AQUI = Path(__file__).resolve().parent
ENTRADA = AQUI.parent / "materiais"
SAIDA = AQUI / "saidas"

# ---- Filtro de figuras que não são conteúdo --------------------------------
AREA_MINIMA = 0.005  # figura com menos de 0,5% da área da página = ícone/selo/logo
MARGEM = 0.08        # 8% superior e inferior da página = cabeçalho/rodapé


def criar_conversor(do_ocr: bool = False) -> DocumentConverter:
    opcoes = PdfPipelineOptions()
    opcoes.do_ocr = do_ocr
    opcoes.images_scale = 2.0              # ~144 DPI, legível para hanzi e pinyin
    opcoes.generate_picture_images = True  # recorta as figuras
    # Tabelas já saem como texto estruturado (pesquisável); imagem delas é dispensável.
    return DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opcoes)}
    )


def eh_ruido(figura, doc: DoclingDocument) -> bool:
    """True para selos, logos e ícones: pequenos ou dentro do cabeçalho/rodapé."""
    if not figura.prov:
        return False
    prov = figura.prov[0]
    pagina = doc.pages[prov.page_no].size
    bbox = prov.bbox.to_top_left_origin(page_height=pagina.height)

    area_rel = (bbox.width * bbox.height) / (pagina.width * pagina.height)
    no_rodape = bbox.t > pagina.height * (1 - MARGEM)  # começa na faixa de baixo
    no_cabecalho = bbox.b < pagina.height * MARGEM     # termina na faixa de cima
    return area_rel < AREA_MINIMA or no_rodape or no_cabecalho


def recuperar_formulas(doc: DoclingDocument) -> int:
    """
    O modelo de layout às vezes marca como fórmula linhas que não são fórmulas
    (nos materiais de chinês, frases inteiras em hanzi). Sem o enriquecimento de
    fórmulas, o Docling deixa o texto vazio e o Markdown mostra só
    <!-- formula-not-decoded -->: o hanzi some. O texto original do PDF continua em
    `orig`, então ele é devolvido e o item vira texto comum. Para fórmulas
    matemáticas de verdade, isso dá o texto linear do PDF, melhor que nada; se um
    material depender delas, a alternativa é ligar opcoes.do_formula_enrichment.
    """
    recuperadas = 0
    for item in doc.texts:
        if item.label == DocItemLabel.FORMULA and not item.text and item.orig:
            item.text = item.orig
            item.label = DocItemLabel.TEXT
            recuperadas += 1
    return recuperadas


def extrair(conversor: DocumentConverter, pdf: Path, saida: Path) -> None:
    inicio = time.perf_counter()
    doc = conversor.convert(pdf).document

    formulas = recuperar_formulas(doc)
    ruido = [f for f in doc.pictures if eh_ruido(f, doc)]
    if ruido:
        doc.delete_items(node_items=ruido)

    # JSON e Markdown compartilham a pasta <nome>_artifacts/. Ela é passada como
    # caminho RELATIVO para que os arquivos guardem links relativos e continuem
    # válidos se saidas/ mudar de lugar. Os nomes das figuras vêm de um hash do
    # conteúdo, então salvar duas vezes não duplica arquivos.
    figuras = Path(f"{pdf.stem}_artifacts")
    json_path = saida / f"{pdf.stem}.json"
    md_path = saida / f"{pdf.stem}.md"
    doc.save_as_json(json_path, artifacts_dir=figuras,
                     image_mode=ImageRefMode.REFERENCED, ensure_ascii=False)
    doc.save_as_markdown(md_path, artifacts_dir=figuras,
                         image_mode=ImageRefMode.REFERENCED)

    print(f"  {doc.num_pages()} páginas, {len(doc.texts)} textos, "
          f"{len(doc.tables)} tabelas, {len(doc.pictures)} figuras "
          f"({len(ruido)} descartadas como ruído), {formulas} fórmulas recuperadas "
          f"como texto, em {time.perf_counter() - inicio:.0f}s")
    print(f"  salvo em {json_path.name} e {md_path.name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--entrada", type=Path, default=ENTRADA)
    parser.add_argument("--saida", type=Path, default=SAIDA)
    parser.add_argument("--forcar", action="store_true",
                        help="reprocessa PDFs que já têm .json na saída")
    parser.add_argument("--ocr", action="store_true",
                        help="habilita OCR (necessário apenas para PDFs escaneados)")
    args = parser.parse_args()

    args.saida.mkdir(parents=True, exist_ok=True)
    pdfs = sorted(p for p in args.entrada.iterdir()
                  if p.is_file() and p.suffix.lower() == ".pdf")
    print(f"{len(pdfs)} PDFs em {args.entrada}")

    conversor = criar_conversor(do_ocr=args.ocr)
    conversor_sem_ocr: DocumentConverter | None = None
    falhas = []
    for n, pdf in enumerate(pdfs, 1):
        if not args.forcar and (args.saida / f"{pdf.stem}.json").exists():
            print(f"[{n}/{len(pdfs)}] {pdf.name}: já extraído, pulando")
            continue
        print(f"[{n}/{len(pdfs)}] {pdf.name}")
        try:
            extrair(conversor, pdf, args.saida)
        except Exception as e:  # um PDF com problema não derruba o lote
            if args.ocr and ("ocr" in str(e).lower() or "weights_only" in str(e)):
                print(f"  AVISO: OCR falhou ({type(e).__name__}); tentando novamente sem OCR...")
                try:
                    if conversor_sem_ocr is None:
                        conversor_sem_ocr = criar_conversor(do_ocr=False)
                    extrair(conversor_sem_ocr, pdf, args.saida)
                    continue
                except Exception as e2:
                    e = e2
            print(f"  ERRO: {e}")
            falhas.append(pdf.name)

    if falhas:
        print(f"\n{len(falhas)} PDF(s) com erro: {', '.join(falhas)}")


if __name__ == "__main__":
    main()
