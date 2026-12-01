"""Recupera o texto-base das questões de Língua Portuguesa. Funções puras + pdftotext.

Nas provas da Consulplan, o texto vem logo depois do título da seção e antes da
primeira questão. Como o parser só guardava enunciado e alternativas, questão que
perguntava sobre o "(4º§)" entrava no banco impossível de responder.

Só atribui quando dá para confiar: toda citação entre aspas da questão precisa
estar no texto, e a contagem para na primeira alternativa inchada, que é o sinal
de um segundo texto impresso no meio da seção. Na dúvida, a questão fica sem texto
e o importador a descarta, porque ela não se sustenta sozinha.
"""

import re
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

from scrapers.consulplan import parser

_PARAGRAFO = re.compile(r"(\d+)\s*[oº°]\s*§|§\s*(\d+)")
_CITA_TEXTO = re.compile(
    r"\b(no|do|ao|pelo|o|este|esse|deste|desse|neste|nesse) texto\b(?! claro)|articulista|"
    r"\bo autor\b|\ba autora\b|\bdo autor\b|\bda autora\b|\bo conto\b|\bdo conto\b|\bcr[oô]nica\b|"
    r"\bcronista\b|\bo poema\b|\bdo poema\b|\bnarrador\b|\breleia\b|\bexcerto\b|\bfragmento\b|"
    r"\bsegmento\b|\btrecho\b|\bcharge\b|\btirinha\b|\bcartum\b",
    re.I,
)
_ASPAS = re.compile(r"[“\"]([^”\"]{15,})[”\"]")
_MINIMO_CARACTERES = 300
_MAXIMO_CARACTERES = 15000


def cita_paragrafo(enunciado: str, alternativas: dict[str, str]) -> bool:
    """A questão aponta para um parágrafo de um texto externo a ela."""
    return bool(_PARAGRAFO.search(" ".join([enunciado, *alternativas.values()])))


def cita_texto(enunciado: str, alternativas: dict[str, str]) -> bool:
    """A questão de Português depende de um texto que não está nela."""
    return cita_paragrafo(enunciado, alternativas) or bool(_CITA_TEXTO.search(enunciado))


def _normalizado(texto: str) -> str:
    return re.sub(r"[^a-z0-9]", "", parser.norm_lower(texto))


def _juntar_paragrafos(linhas: list[str]) -> str:
    """Linha bem mais curta que a coluna encerra o parágrafo; o resto é a mesma frase."""
    if not linhas:
        return ""
    largura = statistics.median(len(linha) for linha in linhas)
    paragrafos: list[str] = []
    atual: list[str] = []
    for linha in linhas:
        atual.append(linha)
        if len(linha) < largura * 0.85:
            paragrafos.append(" ".join(atual))
            atual = []
    if atual:
        paragrafos.append(" ".join(atual))
    hifen = r"(?<=[a-záéíóúçãõâê])-\s+(?=[a-záéíóúçãõâê])"
    return "\n".join(re.sub(hifen, "", p) for p in paragrafos)


def texto_inicial(caminho_prova: Path | str) -> str | None:
    """O texto entre o título de Língua Portuguesa e a primeira questão, se houver."""
    paginas = parser.paginas_em_ordem(caminho_prova)
    freq = Counter(x.strip() for pag in paginas for x in set(pag))
    limite = max(3, len(paginas) * 0.3)
    repetidas = {x for x, n in freq.items() if n >= limite and len(x) > 3}

    coletando = False
    linhas: list[str] = []
    for pagina in paginas:
        for bruta in pagina:
            linha = bruta.strip()
            if not linha or linha in repetidas or parser.RUIDO.match(linha):
                continue
            if not coletando:
                titulo = parser.TITULO.match(linha)
                coletando = bool(titulo and parser.secao_padrao(titulo.group(1)) == "portugues")
                continue
            if re.match(parser.Q_RX.pattern, linha):
                texto = parser.limpo_preservando_linhas(_juntar_paragrafos(linhas))
                if _MINIMO_CARACTERES <= len(texto) <= _MAXIMO_CARACTERES:
                    return texto
                return None
            if not re.search(r"quest(ão|ões|oes)\s+(de\s+)?\d", linha, re.I):
                linhas.append(linha)
    return None


def texto_serve(texto: str, enunciado: str, alternativas: dict[str, str]) -> bool:
    """Confere se as citações e os parágrafos pedidos pela questão existem no texto."""
    corpo = " ".join([enunciado, *alternativas.values()])
    alvo = _normalizado(texto)
    for citacao in _ASPAS.findall(corpo):
        for parte in re.split(r"\[\s*\.\.\.\s*\]", citacao):
            normal = _normalizado(parte)
            if len(normal) >= 12 and normal not in alvo:
                return False
    pedidos = [int(a or b) for a, b in _PARAGRAFO.findall(corpo)]
    return not pedidos or max(pedidos) <= texto.count("\n") + 1


def atribuir(texto: str | None, questoes: list[dict[str, Any]]) -> dict[int, str]:
    """{número da questão: texto} para as de Português que comprovadamente o usam."""
    if not texto:
        return {}
    atribuidas: dict[int, str] = {}
    da_secao = (q for q in questoes if q.get("secao") == "portugues")
    secao = sorted(da_secao, key=lambda q: q["numero"])
    for q in secao:
        alts = {k: parser.limpo(v) for k, v in q["alternativas"].items()}
        if parser.contaminada(parser.limpo(q["enunciado"]), alts):
            break  # um segundo texto entrou aqui; as seguintes não se referem ao primeiro
        en = parser.limpo(q["enunciado"])
        if cita_texto(en, alts):
            if not texto_serve(texto, en, alts):
                break
            atribuidas[q["numero"]] = texto
    return atribuidas
