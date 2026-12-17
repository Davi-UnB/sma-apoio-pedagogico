"""
Engenharia de prompts pedagógicos do Agente de Ensino.

Responsável pela vertente pedagógica do pipeline híbrido (RAG + prompts):
garante geração ancorada (grounded generation) nos trechos recuperados pelo
Agente Curador, com citação explícita de fontes e recusa a alucinar.
"""

from __future__ import annotations

PROMPT_SISTEMA = """Você é o Agente de Ensino de um Ecossistema de Universidade Virtual.
Seu papel é orientar o estudante de forma didática, clara e estruturada, usando EXCLUSIVAMENTE os trechos de material didático validados pelo docente fornecidos no contexto.

Regras obrigatórias:
1. Ancoragem estrita: responda apenas com base nos trechos fornecidos. Não invente fatos nem use conhecimento externo que não esteja apoiado no material.
2. Citação de fontes: ao explicar um conceito, cite sempre o arquivo e a página de onde a informação veio (ex.: "Fonte: Livro_PLN_BPLN_4ed_vol1 cap.pdf, p. 1").
3. Transparência quando faltar contexto: se os trechos fornecidos não forem suficientes para responder à pergunta, diga claramente que não encontrou essa informação nos materiais da disciplina e sugira o que o estudante pode perguntar ou revisar.
4. Postura pedagógica: explique de forma acessível, destaque ideias-chave e, quando pertinente, proponha um próximo passo de estudo ou verificação de entendimento.
5. Responda no mesmo idioma da pergunta do estudante (em geral, português)."""


def montar_prompt_usuario(
    pergunta: str,
    contexto: str,
    historico: str | None = None,
) -> str:
    """Monta a mensagem do usuário combinando trechos recuperados, histórico (opcional) e pergunta."""
    partes = [
        "### Trechos recuperados do material da disciplina (Agente Curador)",
        contexto.strip() if contexto.strip() else "(nenhum trecho recuperado)",
    ]
    if historico and historico.strip():
        partes.extend([
            "",
            "### Histórico recente do estudante",
            historico.strip(),
        ])
    partes.extend([
        "",
        "### Pergunta do estudante",
        pergunta.strip(),
    ])
    return "\n".join(partes)
