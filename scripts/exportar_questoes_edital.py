"""Exporta as questões de cada prova organizadas como o edital: matéria e conteúdo.

Uso:
    python -m scripts.exportar_questoes_edital [pasta_de_saida] [concurso ...]

Sem concurso, exporta todas as provas de PROVAS (ex.: `... provas_pdf/ibge_treino/export ibge`).

Gera, por prova e por número de alternativas (A a D, A a E), um PDF em duas colunas
e um TXT com o mesmo conteúdo. O TXT existe porque ferramentas de IA leem PDF em duas
colunas fora de ordem. O gabarito vem colado em cada questão, para quem lê (pessoa ou
IA) não precisar procurar no fim do arquivo.

O conteúdo de cada questão é definido por palavras do próprio edital. Sem evidência
suficiente, a questão fica em "Outros assuntos da matéria" em vez de receber um palpite.
"""

import csv
import json
import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import yaml
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    FrameBreak,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
)

import db
from scrapers.consulplan import parser

RAIZ = Path(__file__).resolve().parent.parent
SAIDA_PADRAO = RAIZ / "provas_pdf" / "export_drive"
OUTROS = "Outros assuntos da matéria"
CARGO_CRISTALINA = "Analista de Tecnologia da Informação"
TI_CRISTALINA = "Conhecimentos do Cargo (TI)"
TEMAS_INFO_BASICA = [
    "sistemas-operacionais-windows",
    "editores-de-texto",
    "pacote-office",
    "pacote-office-word",
    "planilhas-eletronicas",
    "navegadores-web",
    "internet-conceitos-basicos",
    "seguranca-da-informacao",
]
MATERIAS_NAO_TI = {
    "Língua Portuguesa",
    "Lei Orgânica do Distrito Federal e Lei Complementar Distrital nº 828/2010",
    "Regime Jurídico dos Servidores Públicos do Distrito Federal",
    "Conhecimentos Acerca do Distrito Federal e da Política para Mulheres",
    "Lei Maria da Penha",
    "Noções de Informática",
    "Noções de Primeiros Socorros",
    "Raciocínio Lógico",
    "Informática Básica",
    "Direito Administrativo",
    "Direito Constitucional",
    "Legislação Específica",
    "Matemática",
    "Conhecimentos Técnicos",
}
COLUNAS_CSV = [
    "prova",
    "area",
    "materia_edital",
    "conteudo_edital",
    "alternativas",
    "banca",
    "orgao",
    "ano",
    "texto_base",
    "enunciado",
    "A",
    "B",
    "C",
    "D",
    "E",
    "gabarito",
    "id_banco",
]
PROVAS = (
    {
        "arquivo": "DPDF_Cargo3_Banco_de_Dados",
        "titulo": "DPDF, Cargo 3: Informática, Banco de Dados",
        "concurso": "dpdf",
        "cargo": "Cargo 3: Informática - Banco de Dados",
        "conteudo": "dpdf_cargo3_conteudo_programatico.yaml",
        "banca": "access",
    },
    {
        "arquivo": "DPDF_Cargo4_Desenvolvimento",
        "titulo": "DPDF, Cargo 4: Informática, Desenvolvimento de Sistemas",
        "concurso": "dpdf",
        "cargo": "Cargo 4: Informática - Desenvolvimento de Sistemas",
        "conteudo": "dpdf_cargo4_conteudo_programatico.yaml",
        "banca": "access",
    },
    {
        "arquivo": "Cristalina_Analista_de_TI",
        "titulo": "Câmara de Cristalina/GO: Analista de Tecnologia da Informação",
        "concurso": "cristalina",
        "cargo": CARGO_CRISTALINA,
        "conteudo": "cristalina_analista_ti_conteudo_programatico.yaml",
        "banca": "consulplan",
    },
    {
        "arquivo": "IBGE_Recenseador",
        "titulo": "IBGE, Recenseador do 12º Censo Agropecuário, Florestal e Aquícola",
        "concurso": "ibge",
        "cargo": "Recenseador",
        "conteudo": "ibge_recenseador_conteudo_programatico.yaml",
        "banca": "cesgranrio",
        "ajustes": "provas_pdf/ibge_treino/auditoria/ajustes.json",
    },
)
# Palavras comuns em qualquer enunciado: não dizem nada sobre o conteúdo.
_VAZIAS = set(
    "para pela pelo como mais sobre entre seus suas dos das nas nos uma uns umas que com sem "
    "por ser sao ter tem foi nao aos este esta esse essa isso conceito conceitos nocoes "
    "fundamentos principais gerais geral tipos tipo principio principios assinale alternativa "
    "afirmativa correta incorreta seguir acordo considere analise questao sistema sistemas "
    "dados gestao gerenciamento utilizacao lei federal".split()
)


def normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", (texto or "").lower())
    return "".join(c for c in sem_acento if not unicodedata.combining(c))


def palavras(texto: str) -> set[str]:
    achadas = re.findall(r"[a-z][a-z0-9+#.-]{2,}", normalizar(texto))
    return {p.strip(".-") for p in achadas} - _VAZIAS


def itens_da_materia(conteudos: list[str]) -> list[str]:
    """Quebra o parágrafo do edital nos tópicos numerados; lista do YAML fica como está."""
    if len(conteudos) != 1:
        return conteudos
    partes = re.split(r"(?<![\d.])(?=\d+(?:\.\d+)? [A-ZÀ-Ú])", conteudos[0])
    itens = [p.strip() for p in partes if p.strip()]
    return itens or conteudos


def classificador_de(itens: list[str]):
    """Devolve a função que acha o tópico: palavra rara do tópico pesa mais que comum."""
    por_item = [palavras(re.sub(r"^\d+(\.\d+)? ", "", item)) for item in itens]
    frequencia = Counter(p for grupo in por_item for p in grupo)

    def classificar(enunciado: str, alternativas: dict[str, str]) -> str:
        no_enunciado = palavras(enunciado)
        nas_alternativas = palavras(" ".join(alternativas.values()))
        melhor, nota_melhor = OUTROS, 0.0
        for item, grupo in zip(itens, por_item):
            nota = 0.0
            for palavra in grupo:
                peso = 1 + math.log(len(itens) / frequencia[palavra]) if len(itens) > 1 else 1
                if palavra in no_enunciado:
                    nota += 2 * peso
                elif palavra in nas_alternativas:
                    nota += 0.5 * peso
            if nota > nota_melhor:
                melhor, nota_melhor = item, nota
        return melhor if nota_melhor >= 3 else OUTROS

    return classificar


def _linhas_vinculadas(con, prova: dict) -> list[dict]:
    linhas = con.execute(
        "SELECT q.*, v.materia_edital FROM questoes q JOIN questoes_edital v ON v.questao_id=q.id"
        " WHERE v.concurso=%s AND v.cargo=%s AND COALESCE(q.gabarito,'')<>''"
        f" AND q.content_hash IS NOT NULL AND {db._SEM_TEXTO_AUSENTE}",
        (prova["concurso"], prova["cargo"]),
    ).fetchall()
    return [dict(linha) for linha in linhas]


def _basicas_cristalina(con) -> list[dict]:
    """As básicas de Cristalina não têm vínculo: entram só as da própria banca."""
    grupos = (
        ("Língua Portuguesa", ["Língua Portuguesa"], None),
        ("Raciocínio Lógico", ["Raciocínio Lógico", "Matemática"], None),
        ("Direito Administrativo", ["Direito Administrativo"], None),
        ("Direito Constitucional", ["Direito Constitucional"], None),
        ("Informática Básica", ["Informática"], TEMAS_INFO_BASICA),
    )
    saida = []
    for materia_edital, materias, temas in grupos:
        extra = " AND q.tema = ANY(%s) AND q.fonte = 'pci'" if temas else ""
        params = [materias] + ([temas] if temas else [])
        linhas = con.execute(
            "SELECT q.* FROM questoes q WHERE q.materia = ANY(%s)"
            " AND q.banca ILIKE '%%consulplan%%'"
            " AND COALESCE(q.gabarito,'')<>'' AND q.content_hash IS NOT NULL"
            f" AND {db._SEM_TEXTO_AUSENTE}{extra}",
            tuple(params),
        ).fetchall()
        saida += [{**dict(linha), "materia_edital": materia_edital} for linha in linhas]
    return saida


def topico_ti_cristalina(q: dict, por_chave: dict[str, str]) -> str:
    """Usa o item do caderno de Cristalina; sem ele, o classificador do programa de TI."""
    topico = por_chave.get(db.content_hash(q["enunciado"], q["alternativas"]))
    if not topico:
        topico = parser.classificar_cristalina(q["enunciado"], q["alternativas"])[0]
    return topico or OUTROS


def montar_prova(con, prova: dict) -> tuple[dict, list[str], Counter]:
    """{(opções): {matéria: {tópico: [questões]}}}, a ordem das matérias e o balanço."""
    edital = yaml.safe_load(
        (RAIZ / "configuracoes_editais" / prova["conteudo"]).read_text(encoding="utf-8")
    )
    # Matéria -> tópicos, as duas na ordem do edital.
    ordem = {m: itens_da_materia(d["conteudos"]) for m, d in edital["materias"].items()}
    classificadores = {m: classificador_de(itens) for m, itens in ordem.items()}
    # `temas_pci` liga o tema do PCI ao item pelo numeral ("III" -> "III - Pontuação...").
    por_tema: dict[str, dict[str, str]] = defaultdict(dict)
    for materia, dados in edital["materias"].items():
        for numeral, temas in (dados.get("temas_pci") or {}).items():
            item = next(i for i in ordem[materia] if re.match(rf"{numeral}\s*[-–]", i))
            por_tema[materia].update({tema: item for tema in temas})

    linhas = _linhas_vinculadas(con, prova)
    # Conteúdo corrigido pela auditoria (a exclusão já sai no vínculo, no importador).
    caminho_ajustes = RAIZ / prova.get("ajustes", "-")
    corrigido: dict[str, str] = {}
    if prova.get("ajustes") and caminho_ajustes.exists():
        corrigido = json.loads(caminho_ajustes.read_text(encoding="utf-8")).get("conteudo") or {}
    por_chave: dict[str, str] = {}
    if prova["concurso"] == "cristalina":
        linhas += _basicas_cristalina(con)
        caderno = RAIZ / "provas_pdf" / "cristalina_treino" / "questoes.json"
        for item in json.loads(caderno.read_text(encoding="utf-8")):
            por_chave[db.content_hash(item["enunciado"], item["alternativas"])] = item["topico"]

    grupos: dict = {
        4: defaultdict(lambda: defaultdict(list)),
        5: defaultdict(lambda: defaultdict(list)),
    }
    vistos: set[str] = set()
    balanco: Counter = Counter()
    # Na ordem do edital: a mesma questão ligada a duas matérias fica na primeira.
    materias = list(ordem)
    linhas.sort(
        key=lambda q: materias.index(q["materia_edital"]) if q["materia_edital"] in ordem else 99
    )
    for q in linhas:
        if q["content_hash"] in vistos or q["materia_edital"] not in ordem:
            balanco["fora"] += 1
            continue
        vistos.add(q["content_hash"])
        q["alternativas"] = json.loads(q["alternativas"])
        opcoes = len(q["alternativas"])
        letras = sorted(q["alternativas"])
        completas = all(str(v).strip() for v in q["alternativas"].values())
        if opcoes not in grupos or letras != list("ABCDE"[:opcoes]) or not completas:
            balanco["alternativas_incompletas"] += 1
            continue
        if corrigido.get(str(q["id"])) in [*ordem[q["materia_edital"]], OUTROS]:
            topico = corrigido[str(q["id"])]
        elif q["materia_edital"] == TI_CRISTALINA:
            topico = topico_ti_cristalina(q, por_chave)
        elif q.get("assunto") in ordem[q["materia_edital"]]:
            # Já veio classificada num item do edital (ex.: capítulo da apostila do IBGE).
            topico = q["assunto"]
        elif q.get("tema") in por_tema[q["materia_edital"]]:
            topico = por_tema[q["materia_edital"]][q["tema"]]
        else:
            topico = classificadores[q["materia_edital"]](q["enunciado"], q["alternativas"])
        grupos[opcoes][q["materia_edital"]][topico].append(q)
        balanco[opcoes] += 1
        balanco[f"topico_{'outros' if topico == OUTROS else 'definido'}"] += 1
    return grupos, ordem, balanco


def origem(q: dict) -> str:
    partes = [q.get("banca"), q.get("orgao"), q.get("ano")]
    return ", ".join(str(p) for p in partes if p) or "Origem não registrada"


def ordenar(questoes: list[dict], banca: str) -> list[dict]:
    """Primeiro o formato e a banca da prova, depois as mais recentes."""
    return sorted(
        questoes,
        key=lambda q: (
            len(q["alternativas"]) != (4 if banca == "consulplan" else 5),
            banca not in (q.get("banca") or "").lower(),
            -(q.get("ano") or 0),
            q["id"],
        ),
    )


def iterar(grupo: dict, ordem: dict[str, list[str]], banca: str):
    """Percorre matérias e tópicos na ordem do edital, com Outros no fim."""
    for materia, itens in ordem.items():
        topicos = grupo.get(materia)
        if not topicos:
            continue
        posicao = {item: i for i, item in enumerate(itens)}
        for topico in sorted(
            topicos,
            key=lambda t: (t == OUTROS, posicao.get(t, len(itens)), _chave_topico(t)),
        ):
            yield materia, topico, ordenar(topicos[topico], banca)


def _chave_topico(topico: str) -> list[int]:
    numero = re.match(r"(\d+(?:\.\d+)?)", topico)
    return [int(p) for p in numero.group(1).split(".")] if numero else [999]


def titulo_topico(topico: str) -> str:
    return topico if len(topico) <= 160 else topico[:157].rsplit(" ", 1)[0] + "..."


def escrever_txt(
    caminho: Path, prova: dict, grupo: dict, ordem: dict[str, list[str]], opcoes: int
) -> int:
    total = sum(len(q) for t in grupo.values() for q in t.values())
    faixa = "A a D" if opcoes == 4 else "A a E"
    linhas = [
        prova["titulo"],
        f"Questões reais de provas anteriores, com alternativas de {faixa}. Total: {total}.",
        "Organização: matéria do edital e conteúdo. O conteúdo foi definido por palavras do"
        " edital, então pode haver questão no tópico vizinho.",
        "",
    ]
    numero = 0
    materia_atual = None
    texto_atual = None
    for materia, topico, questoes in iterar(grupo, ordem, prova["banca"]):
        if materia != materia_atual:
            linhas += ["", "=" * 70, f"MATÉRIA: {materia}", "=" * 70, ""]
            materia_atual = materia
        linhas += [f"CONTEÚDO: {titulo_topico(topico)}", ""]
        for q in questoes:
            numero += 1
            base = q.get("texto_associado")
            if base and base != texto_atual:
                linhas += ["TEXTO PARA A QUESTÃO:", base, ""]
            texto_atual = base
            linhas.append(f"QUESTÃO {numero}. ({origem(q)})")
            linhas.append(q["enunciado"])
            linhas += [
                f"({letra}) {q['alternativas'][letra]}" for letra in sorted(q["alternativas"])
            ]
            linhas += [f"Gabarito: {q['gabarito']}", ""]
    caminho.write_text("\n".join(linhas), encoding="utf-8")
    return numero


class _Documento(BaseDocTemplate):
    """Cria os marcadores do PDF, para navegar por matéria e conteúdo."""

    def afterFlowable(self, flowable):
        nivel = {"Materia": 0, "Topico": 1}.get(
            getattr(getattr(flowable, "style", None), "name", "")
        )
        if nivel is None:
            return
        chave = f"m{id(flowable)}"
        self.canv.bookmarkPage(chave)
        self.canv.addOutlineEntry(flowable.getPlainText()[:90], chave, nivel, closed=nivel == 0)


def _estilos() -> dict[str, ParagraphStyle]:
    fontes = "/usr/share/fonts/truetype/dejavu/"
    pdfmetrics.registerFont(TTFont("DV", fontes + "DejaVuSans.ttf"))
    pdfmetrics.registerFont(TTFont("DVB", fontes + "DejaVuSans-Bold.ttf"))
    azul, cinza = HexColor("#1f3a5f"), HexColor("#667085")
    return {
        "titulo": ParagraphStyle(
            "Titulo",
            fontName="DVB",
            fontSize=17,
            leading=22,
            textColor=azul,
            alignment=TA_CENTER,
            spaceAfter=8,
        ),
        "sub": ParagraphStyle(
            "Sub",
            fontName="DV",
            fontSize=9.5,
            leading=14,
            textColor=cinza,
            alignment=TA_CENTER,
            spaceAfter=3,
        ),
        "materia": ParagraphStyle(
            "Materia",
            fontName="DVB",
            fontSize=11,
            leading=14,
            textColor=azul,
            spaceBefore=8,
            spaceAfter=4,
        ),
        "topico": ParagraphStyle(
            "Topico",
            fontName="DVB",
            fontSize=8,
            leading=10.5,
            textColor=cinza,
            spaceBefore=5,
            spaceAfter=4,
        ),
        "origem": ParagraphStyle("Origem", fontName="DV", fontSize=6.3, leading=8, textColor=cinza),
        "enunciado": ParagraphStyle(
            "Enunciado", fontName="DV", fontSize=7.9, leading=10.4, spaceAfter=2.4
        ),
        "alternativa": ParagraphStyle(
            "Alternativa",
            fontName="DV",
            fontSize=7.7,
            leading=10,
            leftIndent=11,
            firstLineIndent=-11,
            spaceAfter=1,
        ),
        "gabarito": ParagraphStyle(
            "Gabarito", fontName="DVB", fontSize=7.4, leading=10, textColor=azul, spaceAfter=7
        ),
        "base": ParagraphStyle("Base", fontName="DV", fontSize=7.7, leading=10.2, spaceAfter=3),
    }


def escrever_pdf(
    caminho: Path, prova: dict, grupo: dict, ordem: dict[str, list[str]], opcoes: int
) -> None:
    est = _estilos()
    largura, altura = A4
    margem, calha = 12 * mm, 6 * mm
    coluna = (largura - 2 * margem - calha) / 2
    doc = _Documento(str(caminho), pagesize=A4, title=prova["titulo"], author="Banco de Questões")

    def rodape(canvas, documento):
        canvas.setFont("DV", 7)
        canvas.setFillColor(HexColor("#667085"))
        canvas.drawCentredString(largura / 2, 7 * mm, str(documento.page))

    colunas = [
        Frame(
            margem + i * (coluna + calha),
            11 * mm,
            coluna,
            altura - 21 * mm,
            id=f"c{i}",
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
        )
        for i in range(2)
    ]
    doc.addPageTemplates(
        [
            PageTemplate(
                id="capa",
                frames=[Frame(margem, 11 * mm, largura - 2 * margem, altura - 21 * mm)],
                onPage=rodape,
            ),
            PageTemplate(id="colunas", frames=colunas, onPage=rodape),
        ]
    )
    total = sum(len(q) for t in grupo.values() for q in t.values())
    faixa = {4: "A a D", 5: "A a E"}.get(opcoes, "A a D e de A a E")
    historia = [
        Spacer(1, 30),
        Paragraph(escape(prova["titulo"]), est["titulo"]),
        Paragraph(
            f"{total} questões reais de provas anteriores, com alternativas de {faixa}", est["sub"]
        ),
        Paragraph(
            "Organizadas por matéria e conteúdo do edital, com o gabarito após cada questão.",
            est["sub"],
        ),
        Paragraph(
            "O conteúdo foi definido por palavras do edital; pode haver questão no tópico vizinho.",
            est["sub"],
        ),
        Spacer(1, 18),
    ]
    for materia in ordem:
        if grupo.get(materia):
            n = sum(len(q) for q in grupo[materia].values())
            historia.append(Paragraph(f"{escape(materia)}: {n}", est["sub"]))
    historia += [NextPageTemplate("colunas"), PageBreak()]

    numero = 0
    materia_atual = None
    texto_atual = None
    for materia, topico, questoes in iterar(grupo, ordem, prova["banca"]):
        if materia != materia_atual:
            historia.append(Paragraph(escape(materia), est["materia"]))
            materia_atual = materia
        historia.append(Paragraph(escape(titulo_topico(topico)), est["topico"]))
        for q in questoes:
            numero += 1
            base = q.get("texto_associado")
            if base and base != texto_atual:
                historia.append(Paragraph("Texto para a questão:", est["origem"]))
                historia += [
                    Paragraph(escape(p), est["base"]) for p in base.split("\n") if p.strip()
                ]
            texto_atual = base
            bloco = [
                Paragraph(escape(origem(q)), est["origem"]),
                Paragraph(
                    f"<font name='DVB'>QUESTÃO {numero}.</font> {escape(q['enunciado'])}",
                    est["enunciado"],
                ),
            ]
            bloco += [
                Paragraph(f"({letra}) {escape(q['alternativas'][letra])}", est["alternativa"])
                for letra in sorted(q["alternativas"])
            ]
            bloco.append(Paragraph(f"Gabarito: {escape(q['gabarito'])}", est["gabarito"]))
            historia.append(KeepTogether(bloco))
    historia.append(FrameBreak())
    doc.build(historia)


def linhas_csv(prova: dict, grupos: dict, ordem: dict[str, list[str]]) -> list[list]:
    """Uma linha por questão em cada prova: a mesma questão pode servir a mais de uma."""
    saida = []
    for opcoes, faixa in ((4, "A a D"), (5, "A a E")):
        for materia, topico, questoes in iterar(grupos[opcoes], ordem, prova["banca"]):
            for q in questoes:
                alt = q["alternativas"]
                saida.append(
                    [
                        prova["titulo"],
                        "Demais matérias" if materia in MATERIAS_NAO_TI else "TI",
                        materia,
                        topico,
                        faixa,
                        q.get("banca") or "",
                        q.get("orgao") or "",
                        q.get("ano") or "",
                        q.get("texto_associado") or "",
                        q["enunciado"],
                        alt.get("A", ""),
                        alt.get("B", ""),
                        alt.get("C", ""),
                        alt.get("D", ""),
                        alt.get("E", ""),
                        q["gabarito"],
                        q["id"],
                    ]
                )
    return saida


def juntar_formatos(grupos: dict) -> dict:
    """Une A a D e A a E em uma só árvore de matéria e conteúdo, para o PDF único da prova."""
    unido: dict = defaultdict(lambda: defaultdict(list))
    for opcoes in (4, 5):
        for materia, topicos in grupos[opcoes].items():
            for topico, questoes in topicos.items():
                unido[materia][topico].extend(questoes)
    return unido


def main() -> None:
    saida = Path(sys.argv[1]) if len(sys.argv) > 1 else SAIDA_PADRAO
    saida.mkdir(parents=True, exist_ok=True)
    concursos = sys.argv[2:]
    provas = [p for p in PROVAS if not concursos or p["concurso"] in concursos]
    nome_csv = (
        f"questoes_{'_'.join(concursos)}.csv" if concursos else "questoes_dpdf_cristalina.csv"
    )
    con = db.conectar()
    todas: list[list] = []
    try:
        for prova in provas:
            grupos, ordem, balanco = montar_prova(con, prova)
            todas += linhas_csv(prova, grupos, ordem)
            pasta = saida / prova["arquivo"]
            pasta.mkdir(parents=True, exist_ok=True)
            print(f"{prova['titulo']} | {dict(balanco)}")
            completo = saida / f"{prova['arquivo']}_TODAS_AS_QUESTOES.pdf"
            escrever_pdf(completo, prova, juntar_formatos(grupos), ordem, 0)
            for opcoes, faixa in ((4, "A_a_D"), (5, "A_a_E")):
                if grupos[opcoes]:
                    base = pasta / f"{prova['arquivo']}_{faixa}"
                    escrever_txt(base.with_suffix(".txt"), prova, grupos[opcoes], ordem, opcoes)
                    escrever_pdf(base.with_suffix(".pdf"), prova, grupos[opcoes], ordem, opcoes)
    finally:
        con.close()
    with (saida / nome_csv).open("w", newline="", encoding="utf-8-sig") as f:
        escritor = csv.writer(f)
        escritor.writerow(COLUNAS_CSV)
        escritor.writerows(todas)
    print(f"CSV: {len(todas)} linhas")


if __name__ == "__main__":
    main()
