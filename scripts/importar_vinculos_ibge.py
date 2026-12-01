"""Liga questões às matérias do edital do IBGE, Recenseador (Edital n.º 03/2026).

Uso:
    python -m scripts.importar_vinculos_ibge [--dry-run]

Duas origens:
- Provas anteriores do IBGE transcritas em `provas_pdf/ibge_treino/extraido/*.json`
  (uma lista de questões por caderno, com o gabarito definitivo). São gravadas como
  `prova_pdf` e ligadas pela seção do caderno. Conhecimentos Técnicos guarda em
  `assunto` o capítulo da apostila do 12º Censo Agro.
- Português e Matemática do acervo PCI, pelos temas de `configuracoes_editais/ibge.yaml`,
  só com alternativas de A a E, que é o formato da prova.

Ficam de fora: questão anulada, gabarito fora das alternativas, menos de 5 alternativas,
trecho ilegível, dependência de figura que não veio no texto e lógica proposicional,
que o edital não cobra em Matemática. Rodar de novo não duplica.
"""

import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import click

import db
import edital_loader
from scrapers.consulplan import parser

TREINO = Path(__file__).resolve().parent.parent / "provas_pdf" / "ibge_treino"
PASTA = TREINO / "extraido"
# Simulados e questões comentadas de cursinho, abertos na web (um JSON por fonte).
PASTA_WEB = TREINO / "extraido_web"
FONTES_WEB = {
    "caimuito": "Caimuito (curso grátis)",
    "dossie": "Dossiê Único (simulado)",
    "resumos360": "Resumos 360 (questão comentada)",
    "tatica": "Tática Concursos (simulado)",
}
# Saída da auditoria conferida: {"excluir": {id: motivo}, "conteudo": {id: item do edital}}.
AJUSTES = TREINO / "auditoria" / "ajustes.json"
CONCURSO = "ibge"
CARGO = "Recenseador"
# A prova é de A a E; provas antigas da Cesgranrio (2010) eram de A a D e entram também.
LETRAS = (["A", "B", "C", "D"], ["A", "B", "C", "D", "E"])
BANCAS = {
    "fgv": "FGV",
    "ibfc": "IBFC",
    "cesgranrio": "CESGRANRIO",
    "ibade": "IBADE",
    "avalia": "Instituto Avalia",
}
# Seção do caderno (sem acento, minúscula) -> matéria do edital. O que não está aqui
# (Ética, Administração, Informática) não cai nesta prova.
SECOES = {
    "lingua portuguesa": "Língua Portuguesa",
    "lingua portuguesa i": "Língua Portuguesa",
    "lingua portuguesa ii": "Língua Portuguesa",
    "portugues": "Língua Portuguesa",
    "matematica": "Matemática",
    "raciocinio logico quantitativo": "Matemática",
    "raciocinio logico": "Matemática",
    "raciocinio logico-matematico": "Matemática",
    "raciocinio logico matematico": "Matemática",
    "conhecimentos tecnicos": "Conhecimentos Técnicos",
    "conhecimentos especificos": "Conhecimentos Técnicos",
}
# Seções que só entram quando a questão bate com um capítulo da apostila (ex.: a
# Geografia da prova de APM traz escala, coordenadas e divisão territorial).
SECOES_PELA_APOSTILA = {"geografia", "geografia e estatistica", "conhecimentos gerais"}
LOGICA = re.compile(
    r"proposi[çc]|tabela[- ]verdade|conectivo|silogismo|tautologi|contradi[çc][ãa]o l[óo]gica"
    r"|equival[êe]ncia l[óo]gica|argumento v[áa]lido|valor l[óo]gico|\bse e somente se\b",
    re.I,
)
# Português do acervo: questão em outra língua ou que cita parágrafo/linha de um texto
# que não veio junto. Conferido numa amostra em 01/12/2026.
LP_FORA = re.compile(
    r"\b(the|which|what|word|students?|el|los|las|línea|término)\b"
    r"|par[áa]grafo|\blinhas? \d|\(l\. ?\d|\bversos? \d",
    re.I,
)


def sem_acento(texto: str) -> str:
    base = unicodedata.normalize("NFKD", (texto or "").lower())
    return "".join(c for c in base if not unicodedata.combining(c)).strip()


def origem_do_arquivo(slug: str) -> tuple[str, int | None, str]:
    """`ibfc2026_acs` -> ("IBFC", 2026, "ACS")."""
    achou = re.match(r"([a-z]+)(\d{4})_(.+)", slug)
    if not achou:
        return slug.upper(), None, ""
    banca = BANCAS.get(achou.group(1), achou.group(1).upper())
    return banca, int(achou.group(2)), achou.group(3).replace("_", " ").upper()


def motivo_para_descartar(item: dict, materia: str) -> str | None:
    """Devolve por que a questão não entra, ou None se entra."""
    alternativas = item.get("alternativas") or {}
    if item.get("anulada") or not item.get("gabarito"):
        return "anulada"
    if sorted(alternativas) not in LETRAS or not all(str(v).strip() for v in alternativas.values()):
        return "alternativas_incompletas"
    if item["gabarito"] not in alternativas:
        return "gabarito_invalido"
    texto = " ".join([item.get("enunciado") or "", *alternativas.values()])
    if "ILEGÍVEL" in texto or "ILEGÍVEL" in (item.get("texto_base") or ""):
        return "ilegivel"
    if item.get("depende_figura"):
        return "depende_figura"
    if materia == "Matemática" and LOGICA.search(texto):
        return "logica_fora_do_edital"
    enunciado = parser.limpo(item["enunciado"])
    if parser.contaminada(enunciado, {k: parser.limpo(v) for k, v in alternativas.items()}):
        return "texto_contaminado"
    if not item.get("texto_base") and parser.incompleta(enunciado):
        return "texto_ausente"
    return None


def origem_web(slug: str, item: dict) -> tuple[str, int | None, str]:
    """`tatica_simulado_gratis_1` -> ("Tática Concursos (simulado)", 2026, "SIMULADO 1")."""
    if item.get("tipo_fonte") == "prova oficial":
        return origem_do_arquivo(re.sub(r"_(\d{4})_", r"\1_", slug, count=1))
    nome = next((v for k, v in FONTES_WEB.items() if slug.startswith(k)), slug)
    numero = re.search(r"_(\d)$", slug)
    return nome, 2026, f"SIMULADO {numero.group(1)}" if numero else "SIMULADO"


def gravar_da_prova(con, slug: str, item: dict, materia: str, stats: Counter) -> int | None:
    """Grava a questão do caderno, se preciso, e devolve o id dela em `questoes`."""
    web = "url_fonte" in item
    banca, ano, cargo = origem_web(slug, item) if web else origem_do_arquivo(slug)
    enunciado = parser.limpo(item["enunciado"])
    alternativas = {k: parser.limpo(v) for k, v in item["alternativas"].items()}
    texto_base = item.get("texto_base")
    questao = {
        "id_qc": f"{'web' if web else 'pdf'}_ibge_{slug}_{item['numero']}",
        "enunciado": enunciado,
        "alternativas": alternativas,
        "gabarito": item["gabarito"],
        "materia": materia,
        "assunto": item.get("topico_apostila") if materia == "Conhecimentos Técnicos" else None,
        "ano": ano,
        "banca": banca,
        "orgao": "IBGE",
        "cargo": cargo,
        "prova": f"IBGE • {banca} • {ano} • {cargo}",
        "fonte": "simulado_web"
        if web and item.get("tipo_fonte") != "prova oficial"
        else "prova_pdf",
        "comentario": f"Fonte: {item['url_fonte']}" if web else None,
        "formato": "multipla_escolha",
        "texto_associado": parser.limpo_preservando_linhas(texto_base) if texto_base else None,
    }
    if db.salvar_questao(con, questao):
        stats["provas_gravadas"] += 1
    else:
        stats["provas_ja_no_banco"] += 1
    linha = con.execute(
        "SELECT id FROM questoes WHERE content_hash=%s",
        (db.content_hash(enunciado, alternativas),),
    ).fetchone()
    return linha["id"] if linha else None


def importar_provas(con, stats: Counter, por_materia: Counter) -> None:
    for arquivo in sorted([*PASTA.glob("*.json"), *PASTA_WEB.glob("*.json")]):
        slug = arquivo.stem
        for item in json.loads(arquivo.read_text(encoding="utf-8")):
            secao = sem_acento(item.get("secao"))
            materia = SECOES.get(secao)
            if secao in SECOES_PELA_APOSTILA and item.get("topico_apostila"):
                materia = "Conhecimentos Técnicos"
            if not materia:
                stats["secao_fora_do_edital"] += 1
                continue
            motivo = motivo_para_descartar(item, materia)
            if motivo:
                stats[f"fora_{motivo}"] += 1
                continue
            questao_id = gravar_da_prova(con, slug, item, materia, stats)
            if questao_id is None:
                stats["fora_sem_id"] += 1
                continue
            db.vincular_questao(con, questao_id, CONCURSO, CARGO, materia)
            por_materia[(f"prova {slug}", materia)] += 1


def importar_acervo(con, por_materia: Counter) -> None:
    """Português e Matemática do PCI pelos temas do edital, só de A a E.

    Refaz os vínculos do acervo a cada rodada, para um tema tirado da seleção sair.
    """
    selecao = edital_loader.obter_selecao(CONCURSO, CARGO)
    con.execute(
        "DELETE FROM questoes_edital WHERE concurso=%s AND cargo=%s"
        " AND questao_id IN (SELECT id FROM questoes WHERE fonte='pci')",
        (CONCURSO, CARGO),
    )
    for materia_edital in ("Língua Portuguesa", "Matemática"):
        filtros = selecao[materia_edital]
        linhas = con.execute(
            "SELECT id, enunciado, alternativas FROM questoes"
            " WHERE materia = ANY(%s) AND tema = ANY(%s) AND fonte = %s"
            " AND COALESCE(gabarito,'') <> '' AND content_hash IS NOT NULL"
            " AND alternativas LIKE '%%\"E\":%%'",
            (filtros["materias"], filtros["temas"], filtros["fonte"]),
        ).fetchall()
        vinculos = []
        for linha in linhas:
            texto = linha["enunciado"] + " " + " ".join(json.loads(linha["alternativas"]).values())
            if materia_edital == "Matemática" and LOGICA.search(texto):
                continue
            if materia_edital == "Língua Portuguesa" and LP_FORA.search(texto):
                continue
            vinculos.append((linha["id"], CONCURSO, CARGO, materia_edital))
        con.executemany(
            "INSERT INTO questoes_edital (questao_id, concurso, cargo, materia_edital)"
            " VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
            vinculos,
        )
        con.commit()
        por_materia[("acervo PCI", materia_edital)] += len(vinculos)


@click.command()
@click.option("--dry-run", is_flag=True, help="Só conta as questões transcritas por arquivo")
def main(dry_run: bool) -> None:
    """Grava e liga as questões do IBGE Recenseador."""
    if dry_run:
        for arquivo in sorted(PASTA.glob("*.json")):
            itens = json.loads(arquivo.read_text(encoding="utf-8"))
            secoes = Counter(item.get("secao") for item in itens)
            click.echo(f"{arquivo.stem}: {len(itens)} | {dict(secoes)}")
        return
    stats: Counter = Counter()
    por_materia: Counter = Counter()
    con = db.conectar()
    try:
        importar_provas(con, stats, por_materia)
        importar_acervo(con, por_materia)
        if AJUSTES.exists():
            excluir = json.loads(AJUSTES.read_text(encoding="utf-8")).get("excluir") or {}
            con.execute(
                "DELETE FROM questoes_edital"
                " WHERE concurso=%s AND cargo=%s AND questao_id = ANY(%s)",
                (CONCURSO, CARGO, [int(i) for i in excluir]),
            )
            con.commit()
            stats["excluidas_pela_auditoria"] = len(excluir)
    finally:
        con.close()
    click.echo(dict(stats))
    for (origem, materia), n in sorted(por_materia.items()):
        click.echo(f"  {origem} | {materia}: {n}")


if __name__ == "__main__":
    main()
