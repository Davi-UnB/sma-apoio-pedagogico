"""
CLI para testar a recuperação de trechos pelo terminal.

Exemplos de uso (de qualquer pasta):
    python curadoria/busca/buscar.py "O que é PLN?"
    python curadoria/busca/buscar.py "Como expressar preferência em chinês?" -k 5
    python curadoria/busca/buscar.py "processamento de linguagem natural" --modo hibrida
    python curadoria/busca/buscar.py   # modo interativo (mantém o modelo na memória)
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import textwrap
import time

from recuperador import MODOS_VALIDOS, TOP_K_PADRAO, Recuperador, ResultadoBusca


def exibir_resultados(
    pergunta: str,
    modo: str,
    resultados: list[ResultadoBusca],
    tempo_ms: float,
    como_json: bool = False,
) -> None:
    if como_json:
        saida = {
            "pergunta": pergunta,
            "modo": modo,
            "tempo_ms": round(tempo_ms, 1),
            "resultados": [
                {**dataclasses.asdict(r), "fonte": r.fonte}
                for r in resultados
            ],
        }
        print(json.dumps(saida, ensure_ascii=False, indent=2))
        return

    rotulo_score = "similaridade" if modo == "densa" else ("RRF" if modo == "hibrida" else "rank")
    print(f"\n== Busca ({modo}) | {len(resultados)} resultado(s) em {tempo_ms:.0f} ms")
    print(f"   Pergunta: {pergunta}")

    if not resultados:
        print("   Nenhum trecho encontrado.")
        return

    for pos, r in enumerate(resultados, start=1):
        print(f"\n  [{pos}] {rotulo_score}={r.pontuacao:.4f}  |  {r.fonte}  |  id={r.id}")
        if r.secao:
            print(f"      seção: {r.secao}")
        trecho = r.texto if len(r.texto) <= 800 else r.texto[:800] + " [...]"
        print(textwrap.indent(trecho, "      | "))


def executar_uma(
    rec: Recuperador,
    pergunta: str,
    k: int,
    modo: str,
    arquivo: str | None,
    como_json: bool,
) -> None:
    inicio = time.perf_counter()
    resultados = rec.buscar(pergunta, k=k, modo=modo, arquivo=arquivo)
    tempo_ms = (time.perf_counter() - inicio) * 1000
    exibir_resultados(pergunta, modo, resultados, tempo_ms, como_json=como_json)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Busca os trechos mais relevantes na base vetorial da curadoria."
    )
    parser.add_argument(
        "pergunta",
        nargs="?",
        help="pergunta a pesquisar (se omitida, abre o modo interativo)",
    )
    parser.add_argument(
        "-k",
        "--top-k",
        type=int,
        default=TOP_K_PADRAO,
        help=f"quantidade de trechos retornados (padrão: {TOP_K_PADRAO})",
    )
    parser.add_argument(
        "--modo",
        choices=MODOS_VALIDOS,
        default="densa",
        help="tipo de recuperação: densa (baseline), textual ou hibrida (RRF)",
    )
    parser.add_argument(
        "--arquivo",
        default=None,
        help="filtra resultados por nome exato do PDF de origem",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="imprime o resultado em JSON estruturado",
    )
    args = parser.parse_args()

    rec = Recuperador()
    if args.modo in ("densa", "hibrida"):
        if not args.json:
            print("Carregando modelo de embedding...")
        rec.aquecer()

    if args.pergunta:
        executar_uma(rec, args.pergunta, args.top_k, args.modo, args.arquivo, args.json)
        return

    print(f"Modo interativo ({args.modo}, top-{args.top_k}). Pressione Enter vazio para sair.")
    while True:
        try:
            pergunta = input("\nPergunta > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not pergunta:
            break
        executar_uma(rec, pergunta, args.top_k, args.modo, args.arquivo, args.json)


if __name__ == "__main__":
    main()
