"""Liga questões reais às matérias do edital da DPDF, a partir da auditoria.

Uso:
    python -m scripts.importar_vinculos_edital [--dry-run]

Lê `provas_pdf/dpdf_treino/auditado/vinculos_edital.json`, gerado da auditoria por
matéria e por cargo. Questão que veio do PCI já está no banco e só ganha o vínculo.
A que veio de prova é gravada antes. Rodar de novo não duplica.

Ficam de fora: gabarito preliminar, gabarito que não está entre as alternativas,
questão adaptada (Cebraspe convertida) e enunciado que perdeu texto ou figura.
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import click

import db
from scrapers.consulplan import parser

ARQUIVO = (
    Path(__file__).resolve().parent.parent
    / "provas_pdf"
    / "dpdf_treino"
    / "auditado"
    / "vinculos_edital.json"
)
CONCURSO = "dpdf"
CARGOS = (
    "Cargo 3: Informática - Banco de Dados",
    "Cargo 4: Informática - Desenvolvimento de Sistemas",
)
# O caderno de básicas não passou pela auditoria por matéria. Estas têm tema fechado,
# então a questão precisa citá-lo. Português e Noções de Informática ficam de fora
# porque o nome da matéria não tem palavra que as identifique.
EXIGE_TEMA = {
    "Conhecimentos Acerca do Distrito Federal e da Política para Mulheres": re.compile(
        r"distrito federal|bras[íi]lia|distrital|\bride\b", re.I
    ),
    "Lei Maria da Penha": re.compile(r"maria da penha|11\.340|viol[êe]ncia dom[ée]stica", re.I),
    "Noções de Primeiros Socorros": re.compile(
        r"socorr|\brcp\b|reanima|parada card|queimadura|hemorrag|fratura|engasg|desmaio|"
        r"convuls|estado de choque|heimlich|acidentad|v[íi]tima",
        re.I,
    ),
}


def gravar_de_prova(con, item: dict, stats: Counter) -> int | None:
    """Grava a questão vinda de prova, se preciso, e devolve o id dela em `questoes`."""
    achou = re.search(r"prova real (\d+) Q(\d+)", item["fonte_origem"])
    enunciado = parser.limpo(item["enunciado"])
    alternativas = {k: parser.limpo(v) for k, v in item["alternativas"].items()}
    gabarito = (item["gabarito"] or "").strip()
    if gabarito not in alternativas or len(alternativas) < 4:
        stats["fora_gabarito_invalido"] += 1
        return None
    if parser.contaminada(enunciado, alternativas) or parser.incompleta(enunciado):
        stats["fora_texto_incompleto"] += 1
        return None
    ano = int(item["ano"]) if str(item.get("ano") or "").isdigit() else None
    questao = {
        "id_qc": f"pdf_dpdf_{achou.group(1)}_{achou.group(2)}",
        "enunciado": enunciado,
        "alternativas": alternativas,
        "gabarito": gabarito,
        "materia": "Informática",
        "categoria": "informatica",
        "ano": ano,
        "banca": item.get("banca"),
        "orgao": item.get("orgao"),
        "prova": f"qconcursos-{achou.group(1)}",
        "fonte": "prova_pdf",
        "formato": "multipla_escolha",
    }
    if db.salvar_questao(con, questao):
        stats["provas_gravadas"] += 1
    else:
        stats["provas_ja_no_banco"] += 1
    linha = con.execute(
        "SELECT id FROM questoes WHERE content_hash=%s",
        (db.content_hash(enunciado, alternativas),),
    ).fetchone()
    if not linha:
        stats["fora_enunciado_repetido"] += 1
        return None
    return linha["id"]


def id_do_item(con, item: dict, stats: Counter) -> int | None:
    """Resolve a questão real de um item da auditoria, conforme a origem dela."""
    origem = item["fonte_origem"]
    if "PRELIMINAR" in (item.get("aviso") or ""):
        stats["fora_gabarito_preliminar"] += 1
        return None
    pci = re.search(r"banco PCI #(\d+)", origem)
    if pci:
        linha = con.execute("SELECT id FROM questoes WHERE id=%s", (int(pci.group(1)),)).fetchone()
        return linha["id"] if linha else None
    if "prova real" in origem:
        return gravar_de_prova(con, item, stats)
    stats["fora_adaptada"] += 1
    return None


@click.command()
@click.option("--dry-run", is_flag=True, help="Só lê o arquivo e conta os itens")
def main(dry_run: bool) -> None:
    """Grava os vínculos das questões específicas e das básicas dos dois cargos."""
    dados = json.loads(ARQUIVO.read_text(encoding="utf-8"))
    stats: Counter = Counter()
    por_materia: Counter = Counter()
    if dry_run:
        click.echo(f"Específicas: {len(dados['especificas'])} | Básicas: {len(dados['basicas'])}")
        return
    con = db.conectar()
    try:
        for item in dados["especificas"]:
            questao_id = id_do_item(con, item, stats)
            if questao_id is None:
                continue
            for cargo, materia in item["vinculos"]:
                db.vincular_questao(con, questao_id, CONCURSO, cargo, materia)
                por_materia[(cargo[:7], materia)] += 1
        for texto_id, materia in dados["basicas"].items():
            linha = con.execute(
                "SELECT id, enunciado FROM questoes WHERE id=%s", (int(texto_id),)
            ).fetchone()
            if not linha:
                stats["basica_sem_questao"] += 1
                continue
            regra = EXIGE_TEMA.get(materia)
            if regra and not regra.search(linha["enunciado"]):
                stats["basica_fora_do_tema"] += 1
                continue
            for cargo in CARGOS:
                db.vincular_questao(con, linha["id"], CONCURSO, cargo, materia)
                por_materia[(cargo[:7], materia)] += 1
        click.echo(dict(stats))
        for (cargo, materia), n in sorted(por_materia.items()):
            click.echo(f"  {cargo} | {materia}: {n}")
    finally:
        con.close()


if __name__ == "__main__":
    main()
