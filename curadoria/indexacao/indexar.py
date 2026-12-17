"""
Indexação: carregar -> dividir -> gerar embeddings -> guardar.

Uso (de qualquer pasta):
    python indexar.py              # indexa tudo no PostgreSQL
    python indexar.py --sem-banco  # só divide e mostra as conferências (rápido,
                                   # não carrega o modelo nem precisa do banco)

Antes de gravar, mostra as três conferências do chunking:
    1. quantos trechos cada arquivo gerou;
    2. o tamanho dos trechos (muitos minúsculos ou enormes indicam problema);
    3. trechos sorteados para ler: o texto faz sentido sozinho? A página bate com o PDF?
"""

import argparse
import random
import statistics
import textwrap
from collections import Counter

import config
from carregar import carregar
from dividir import Trecho, criar_chunker, dividir


def conferir_quantidade(por_arquivo: dict[str, list[Trecho]]) -> None:
    print("\n== 1. Trechos por arquivo")
    for arquivo, trechos in por_arquivo.items():
        n = len(trechos)
        alerta = ""
        if n < config.MIN_TRECHOS_ARQUIVO:
            alerta = "  <-- nenhum trecho: a extração falhou?"
        elif n > config.MAX_TRECHOS_ARQUIVO:
            alerta = "  <-- trechos demais: chunking fragmentado?"
        paginas = {p for t in trechos for p in t.paginas}
        print(f"  {n:5d}  {arquivo}  ({len(paginas)} páginas com texto){alerta}")
        repetidos = [i for i, c in Counter(t.id for t in trechos).items() if c > 1]
        if repetidos:
            print(f"         ids repetidos: {repetidos[:5]}")


def conferir_tamanho(trechos: list[Trecho]) -> None:
    print(f"\n== 2. Tamanho dos trechos (tokens do {config.MODELO_EMBEDDING}, "
          f"com títulos; limite {config.MAX_TOKENS})")
    tamanhos = sorted(t.n_tokens for t in trechos)
    decis = statistics.quantiles(tamanhos, n=10) if len(tamanhos) > 1 else tamanhos * 9
    print(f"  mín {tamanhos[0]} | p10 {decis[0]:.0f} | mediana {statistics.median(tamanhos):.0f}"
          f" | p90 {decis[-1]:.0f} | máx {tamanhos[-1]}")
    minusculos = [t for t in trechos if t.n_tokens < config.TRECHO_MINUSCULO]
    estourados = [t for t in trechos if t.n_tokens > config.MAX_TOKENS]
    print(f"  {len(minusculos)} minúsculos (< {config.TRECHO_MINUSCULO} tokens), "
          f"{len(estourados)} acima do limite")
    for t in minusculos[:5]:
        print(f"    minúsculo: {t.id}: {t.texto[:70]!r}")
    for t in estourados[:5]:
        print(f"    acima do limite: {t.id} ({t.n_tokens} tokens)")


def conferir_amostra(trechos: list[Trecho], k: int) -> None:
    print(f"\n== 3. {k} trechos sorteados (semente {config.SEMENTE}): leia e confira no PDF")
    sorteio = random.Random(config.SEMENTE).sample(trechos, min(k, len(trechos)))
    for t in sorteio:
        paginas = ", ".join(map(str, t.paginas)) or "?"
        print(f"\n  [{t.id}]  {t.arquivo}  p. {paginas}  ({t.n_tokens} tokens)")
        print(f"  seção: {t.secao or '(sem título)'}")
        texto = t.texto if len(t.texto) <= 800 else t.texto[:800] + " [...]"
        print(textwrap.indent(texto, "    | "))


def gravar(por_arquivo: dict[str, list[Trecho]]) -> None:
    # Importados só aqui para que --sem-banco não precise do modelo nem do banco.
    import armazenar
    from vetorizar import carregar_modelo, dimensao, vetorizar

    print(f"\n== Embeddings e gravação ({config.MODELO_EMBEDDING})")
    modelo = carregar_modelo()
    with armazenar.conectar(config.DATABASE_URL) as conn:
        base_id = armazenar.registrar_base(conn, config.descricao_base(), dimensao(modelo))
        print(f"  base {base_id}: {config.descricao_base()}")
        for arquivo, trechos in por_arquivo.items():
            if not trechos:
                continue
            print(f"  {arquivo}: {len(trechos)} trechos")
            vetorizar(modelo, trechos)
            removidos = armazenar.salvar_arquivo(conn, base_id, arquivo, trechos)
            if removidos:
                print(f"    {removidos} trechos antigos removidos")

        print(f"\n  No banco (base {base_id}):")
        for arquivo, n in armazenar.contar_por_arquivo(conn, base_id).items():
            print(f"  {n:5d}  {arquivo}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Indexa os JSON do extrator no banco vetorial.")
    parser.add_argument("--sem-banco", action="store_true",
                        help="só divide e confere; não gera embeddings nem grava")
    parser.add_argument("--amostras", type=int, default=config.AMOSTRAS)
    args = parser.parse_args()

    chunker = criar_chunker()
    por_arquivo: dict[str, list[Trecho]] = {}
    for arquivo, doc in carregar(config.DIR_JSON):
        por_arquivo[arquivo] = dividir(chunker, arquivo, doc)

    todos = [t for trechos in por_arquivo.values() for t in trechos]
    conferir_quantidade(por_arquivo)
    if not todos:
        raise SystemExit("\nnenhum trecho gerado; nada a indexar")
    conferir_tamanho(todos)
    conferir_amostra(todos, args.amostras)

    if not args.sem_banco:
        gravar(por_arquivo)


if __name__ == "__main__":
    main()
