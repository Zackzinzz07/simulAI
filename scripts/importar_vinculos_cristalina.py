"""Liga as questões de TI à matéria "Conhecimentos do Cargo (TI)" de Cristalina.

Uso:
    python -m scripts.importar_vinculos_cristalina

Duas origens, ambas classificadas nos itens do programa de TI do edital:
  1. O caderno de treino de Cristalina (`provas_pdf/cristalina_treino/questoes.json`).
  2. As questões reais ligadas ao Cargo 4 da DPDF que também caem no programa de
     Cristalina. Os editais só se cruzam em parte (banco, segurança, ITIL, nuvem,
     web básica), então cada uma precisa passar pelo classificador do edital.

Rodar de novo não duplica.
"""

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import click

import db
from scrapers.consulplan import parser

CADERNO = (
    Path(__file__).resolve().parent.parent
    / "provas_pdf"
    / "cristalina_treino"
    / "questoes.json"
)
CONCURSO = "cristalina"
CARGO = "Analista de Tecnologia da Informação"
MATERIA = "Conhecimentos do Cargo (TI)"
CARGO_DPDF = "Cargo 4: Informática - Desenvolvimento de Sistemas"
# Matérias do Cargo 4 sem par no programa de Cristalina ficam de fora de antemão.
MATERIAS_DPDF_EM_COMUM = (
    "Banco de Dados e Gestão de Dados",
    "Segurança da Informação e Desenvolvimento Seguro",
    "Gestão e Governança de Tecnologia da Informação",
    "Arquitetura de Software",
    "DevOps e Entrega de Software",
    "Desenvolvimento de Sistemas",
)


def id_no_banco(con, item: dict) -> int | None:
    """Acha a questão do caderno no banco, pelo id guardado ou pelo conteúdo."""
    if item.get("id_banco"):
        linha = con.execute("SELECT id FROM questoes WHERE id=%s", (item["id_banco"],)).fetchone()
        return linha["id"] if linha else None
    chave = db.content_hash(item["enunciado"], item["alternativas"])
    linha = con.execute("SELECT id FROM questoes WHERE content_hash=%s", (chave,)).fetchone()
    return linha["id"] if linha else None


def gabarito_confere(con, questao_id: int, item: dict) -> bool:
    """O gabarito do caderno precisa ser o mesmo do banco."""
    linha = con.execute("SELECT gabarito FROM questoes WHERE id=%s", (questao_id,)).fetchone()
    return (linha["gabarito"] or "").strip() == item["gabarito"]


@click.command()
def main() -> None:
    """Grava os vínculos das duas origens e mostra quantas entraram."""
    stats: Counter = Counter()
    con = db.conectar()
    try:
        for item in json.loads(CADERNO.read_text(encoding="utf-8")):
            questao_id = id_no_banco(con, item)
            if questao_id is None:
                stats["caderno_fora_do_banco"] += 1
            elif not gabarito_confere(con, questao_id, item):
                stats["caderno_gabarito_diferente"] += 1
            else:
                db.vincular_questao(con, questao_id, CONCURSO, CARGO, MATERIA)
                stats["caderno_ligadas"] += 1

        linhas = con.execute(
            "SELECT q.id, q.enunciado, q.alternativas FROM questoes q"
            " JOIN questoes_edital v ON v.questao_id = q.id"
            " WHERE v.concurso='dpdf' AND v.cargo=%s AND v.materia_edital = ANY(%s)",
            (CARGO_DPDF, list(MATERIAS_DPDF_EM_COMUM)),
        ).fetchall()
        for linha in linhas:
            alternativas = json.loads(linha["alternativas"])
            topico, _ = parser.classificar_cristalina(linha["enunciado"], alternativas)
            if topico:
                db.vincular_questao(con, linha["id"], CONCURSO, CARGO, MATERIA)
                stats["dpdf_ligadas"] += 1
            else:
                stats["dpdf_fora_do_programa"] += 1
        total = con.execute(
            "SELECT COUNT(*) AS n FROM questoes_edital WHERE concurso=%s AND materia_edital=%s",
            (CONCURSO, MATERIA),
        ).fetchone()["n"]
        click.echo(f"{dict(stats)} | total ligado à matéria: {total}")
    finally:
        con.close()


if __name__ == "__main__":
    main()
