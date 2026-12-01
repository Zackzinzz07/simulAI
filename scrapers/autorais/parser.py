"""Lê as questões autorais de `provas_pdf/dpdf_treino/autorais/*.txt`. Puro, sem I/O.

Formato de cada arquivo:

    #Nome da disciplina no edital

    @item do edital|gabarito|justificativa
    Enunciado, em uma ou mais linhas.
    A) alternativa
    ...
    E) alternativa
"""

import re
from typing import Any

_ALTERNATIVA = re.compile(r"^([A-E])\)\s*(.*)$")


def extrair_questoes(texto: str) -> list[dict[str, Any]]:
    """Devolve as questões do arquivo. Bloco sem gabarito válido é ignorado."""
    materia = ""
    questoes: list[dict[str, Any]] = []
    for bloco in re.split(r"(?m)^(?=[@#])", texto):
        if bloco.startswith("#"):
            materia = bloco[1:].strip()
            continue
        if not bloco.startswith("@"):
            continue
        cabecalho, *corpo = bloco.splitlines()
        partes = cabecalho[1:].split("|", 2)
        if len(partes) != 3:
            continue
        item, gabarito, justificativa = partes
        enunciado: list[str] = []
        alternativas: dict[str, str] = {}
        atual = None
        for linha in corpo:
            achou = _ALTERNATIVA.match(linha)
            if achou:
                atual = achou.group(1)
                alternativas[atual] = achou.group(2).strip()
            elif atual:
                if linha.strip():
                    alternativas[atual] += " " + linha.strip()
            elif linha.strip():
                enunciado.append(linha.rstrip())
        if not enunciado or gabarito.strip() not in alternativas:
            continue
        questoes.append(
            {
                "materia": materia,
                "assunto": item.strip(),
                "gabarito": gabarito.strip(),
                "comentario": justificativa.strip(),
                "enunciado": "\n".join(enunciado),
                "alternativas": alternativas,
            }
        )
    return questoes
