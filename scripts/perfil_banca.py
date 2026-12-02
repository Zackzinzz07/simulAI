"""Medição pura do estilo de cobrança de bancas examinadoras.

Recebe listas de questões (dicionários com materia, enunciado, alternativas,
formato e texto_base opcionais) e devolve estatísticas agregadas no total e por grupo de
matéria, sem qualquer acesso a banco de dados, rede ou sistema de arquivos.

Regra do projeto: NUNCA incluir texto de questão no resultado além das
aberturas de 3 palavras.
"""

from __future__ import annotations

import json
import re
import statistics
import unicodedata
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

GRUPOS_MATERIA: tuple[str, ...] = (
    "lingua_portuguesa",
    "matematica_raciocinio",
    "informatica",
    "direito",
    "conhecimentos_especificos",
)

ALIASES_BANCA: dict[str, tuple[str, ...]] = {
    "cebraspe": (
        "CEBRASPE",
        "CESPE",
        "CESPE / CEBRASPE",
        "CESPE/CEBRASPE",
        "CEBRASPE (CESPE)",
    ),
    "fgv": (
        "FGV",
        "FGV CONHECIMENTO",
        "FGV CONCURSOS",
        "FUNDAÇÃO GETULIO VARGAS",
        "FUNDAÇÃO GETÚLIO VARGAS",
        "FUNDAÇÃO GETULIO VARGAS FGV",
    ),
    "vunesp": (
        "VUNESP",
        "FUNDAÇÃO VUNESP",
    ),
    "consulplan": (
        "CONSULPLAN",
        "INSTITUTO CONSULPLAN",
    ),
    "quadrix": (
        "QUADRIX",
        "INSTITUTO QUADRIX",
    ),
    "aocp": (
        "AOCP",
        "INSTITUTO AOCP",
    ),
    "access": (
        "ACCESS",
        "INSTITUTO ACCESS",
    ),
    "objetiva": (
        "OBJETIVA",
        "OBJETIVA CONCURSOS",
        "OBJETIVA INSTITUTO",
    ),
    "avanca_sp": (
        "AVANÇA SP",
        "AVANÇASP",
        "AVANCA SP",
        "AVANCASP",
    ),
    "legalle": (
        "LEGALLE",
        "LEGALLE CONCURSOS",
        "INSTITUTO LEGALLE",
    ),
    "fundep": (
        "FUNDEP",
        "FUNDEP (GESTÃO DE CONCURSOS)",
        "FUNDEP GESTÃO DE CONCURSOS",
    ),
    "fcc": (
        "FCC",
        "FUNDAÇÃO CARLOS CHAGAS",
    ),
    "cesgranrio": (
        "CESGRANRIO",
        "FUNDAÇÃO CESGRANRIO",
    ),
    "ibfc": (
        "IBFC",
        "INSTITUTO BRASILEIRO DE FORMAÇÃO E CAPACITAÇÃO",
    ),
    "iades": (
        "IADES",
        "INSTITUTO AMERICANO DE DESENVOLVIMENTO",
    ),
    "fundatec": (
        "FUNDATEC",
    ),
    "idecan": (
        "IDECAN",
    ),
    "selecon": (
        "SELECON",
        "INSTITUTO SELECON",
    ),
    "ibade": (
        "IBADE",
    ),
    "fepese": (
        "FEPESE",
    ),
    "faurgs": (
        "FAURGS",
    ),
    "idib": (
        "IDIB",
    ),
    "fumarc": (
        "FUMARC",
    ),
}

NOMES_OFICIAIS_BANCA: dict[str, str] = {
    "cebraspe": "CEBRASPE (Cespe)",
    "fgv": "Fundação Getulio Vargas (FGV)",
    "vunesp": "Fundação VUNESP",
    "consulplan": "Instituto Consulplan",
    "quadrix": "Instituto Quadrix",
    "aocp": "Instituto AOCP",
    "access": "Instituto Access",
    "objetiva": "Objetiva Concursos",
    "avanca_sp": "Avança SP",
    "legalle": "Legalle Concursos",
    "fundep": "FUNDEP (Gestão de Concursos)",
    "fcc": "Fundação Carlos Chagas (FCC)",
    "cesgranrio": "Fundação Cesgranrio",
    "ibfc": "Instituto Brasileiro de Formação e Capacitação (IBFC)",
    "iades": "Instituto Americano de Desenvolvimento (IADES)",
    "fundatec": "FUNDATEC",
    "idecan": "IDECAN",
    "selecon": "Instituto Selecon",
    "ibade": "IBADE",
    "fepese": "FEPESE",
    "faurgs": "FAURGS",
    "idib": "IDIB",
    "fumarc": "FUMARC",
}

_ORDEM_COMANDO: tuple[str, ...] = ("opção", "alternativa", "assertiva", "item")
_FONTES_AGREGADOR: tuple[str, ...] = ("pci", "qconcursos")

_RX_EXCETO = re.compile(r"\bEXCETO\b")
_RX_NEGATIVA = re.compile(r"\b(?:NÃO|INCORRET[AO]S?)\b")
_MARCADOR_I = r"(?<![\w])(?<!grau )(?<!Grau )(?:\(I\)\.?|I(?:[ \t]*[-–—]|[.)]))"
_MARCADOR_II = r"(?<![\w])(?<!grau )(?<!Grau )(?:\(II\)\.?|II(?:[ \t]*[-–—]|[.)]))"
_RX_AFIRMATIVAS = re.compile(
    rf"{_MARCADOR_I}\s+\S.*?{_MARCADOR_II}\s+\S",
    re.DOTALL,
)
_RX_VF_TEXTO = re.compile(
    r"\(\s*[VF]\s*\)"
    r"|(?:\b[VF]\s*[-–—,;/]\s*[VF]\s*[-–—,;/]\s*[VF]\b)"
    r"|\b(?:V\s+ou\s+F|verdadeir[oa]\s+ou\s+fals[oa])\b",
    re.IGNORECASE,
)
_RX_VF_ALTERNATIVA = re.compile(r"^\s*[VF](?:\s*[,;\-–—/\s]\s*[VF])+\s*\.?\s*$")
_RX_LACUNA = re.compile(
    r"_{3,}|\(\s*(?:\.{3,}|…+)\s*\)|\[\s*(?:\.{3,}|…+)\s*\]|\blacunas?\b",
    re.IGNORECASE,
)
_RX_CASO_PRATICO = re.compile(
    r"\b(?:"
    r"considere\s+que|suponha\s+que|imagine\s+que|admita\s+que|hipoteticamente"
    r"|determinad[oa]\s+(?:empresa|servidor|município|órgão|cidadão|usuário|paciente|cliente)"
    r"|um(?:a)?\s+(?:servidor|funcionário|usuário|paciente|cliente|contribuinte|cidadão|morador"
    r"|recenseador|empresa|agência)\s+(?:públic[oa]\s+)?"
    r"(?:que|foi|recebeu|estava|pretende|deseja|solicitou|realizou|cometeu)"
    r"|Sr\.|Sra\."
    r"|João|Maria|José|Carlos|Ana|Pedro|Paulo|Lucas|Marcos|Fernanda|Juliana|Mariana"
    r"|Roberto|Ricardo|Bruno|Rafael|Patrícia|Camila|Antônio|Cláudio|Sérgio|Mônica"
    r"|Beatriz|Gabriel|Thiago|Felipe|Rodrigo|Eduardo|Renata"
    r")\b"
)
_RX_PERGUNTA = re.compile(r"\?[\s\"'”’)]*$")
_RX_INCOMPLETA_SINAL = re.compile(r"(?:\.{3}|…|[:;,\-–—_])[\s\"'”’)]*$")
_RX_TERMINA_PONTO = re.compile(r"[.!][\s\"'”’)]*$")

_RX_COMANDO: dict[str, re.Pattern[str]] = {
    "opção": re.compile(r"\bop(?:ç[aã]o|ções|cao|coes)\b", re.IGNORECASE),
    "alternativa": re.compile(r"\balternativas?\b", re.IGNORECASE),
    "assertiva": re.compile(r"\bassertivas?\b", re.IGNORECASE),
    "item": re.compile(r"\b(?:item|itens)\b", re.IGNORECASE),
}

_STRIP_TOKEN = ".,;:!?\"'()[]{}«»“”‘’–—-"


def _normalizar_texto(texto: str) -> str:
    """Remove acentos e reduz espaços para comparações simples."""
    nfkd = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", sem_acento).strip().lower()


def normalizar_slug_banca(nome: str) -> str | None:
    """Converte um nome ou apelido de banca para seu slug canônico."""
    if not nome or not nome.strip():
        return None
    alvo = _normalizar_texto(nome)
    if alvo in ALIASES_BANCA:
        return alvo
    for slug, variantes in ALIASES_BANCA.items():
        if any(_normalizar_texto(v) == alvo for v in variantes):
            return slug
    return None


def variantes_banca(slug: str) -> list[str]:
    """Devolve todas as variantes conhecidas (em minúsculas) para consulta no banco."""
    slug_norm = normalizar_slug_banca(slug)
    if slug_norm is None:
        raise ValueError(f"Banca desconhecida: '{slug}'.")
    return sorted({v.strip().lower() for v in ALIASES_BANCA[slug_norm]})


def classificar_grupo_materia(materia: str | None) -> str:
    """Agrupa o nome da matéria em um dos 5 grandes grupos de cobrança."""
    if not materia:
        return "conhecimentos_especificos"
    norm = _normalizar_texto(materia)
    if any(t in norm for t in ("portugues", "redacao", "interpretacao de texto")):
        return "lingua_portuguesa"
    if any(t in norm for t in ("matematic", "raciocinio", "estatistic")) or re.search(
        r"\brlm\b", norm
    ):
        return "matematica_raciocinio"
    if any(
        t in norm
        for t in (
            "informatic",
            "tecnologia da informacao",
            "banco de dados",
            "redes de computadores",
            "seguranca da informacao",
            "ciencia da computacao",
            "sistemas operacionais",
        )
    ) or re.search(r"\bti\b", norm):
        return "informatica"
    if (
        "direito" in norm
        or "legislacao" in norm
        or "constitucional" in norm
        or "estatuto" in norm
    ):
        return "direito"
    return "conhecimentos_especificos"


def _extrair_alternativas(raw: Any) -> dict[str, str]:
    """Normaliza alternativas para um dicionário {letra: texto}."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return {}
    if isinstance(raw, Mapping):
        return {str(k).strip(): str(v).strip() for k, v in raw.items() if v is not None}
    if isinstance(raw, (list, tuple)):
        return {chr(65 + i): str(v).strip() for i, v in enumerate(raw) if v is not None}
    return {}


def _eh_certo_errado(alternativas: dict[str, str]) -> bool:
    """Identifica questão Certo/Errado (2 alternativas ou textos só Certo/Errado)."""
    if not alternativas:
        return False
    if len(alternativas) == 2:
        return True
    valores = {v.strip().lower() for v in alternativas.values() if v.strip()}
    return bool(valores) and valores.issubset({"certo", "errado"})


def _resolver_formato(q: Mapping[str, Any], alternativas: dict[str, str]) -> str:
    """Usa a coluna formato quando preenchida; cai na heurística quando faltar."""
    formato_bruto = str(q.get("formato") or "").strip().lower()
    if formato_bruto in ("certo_errado", "multipla_escolha"):
        return formato_bruto
    return "certo_errado" if _eh_certo_errado(alternativas) else "multipla_escolha"


def _percentil(valores_ordenados: list[int], p: float) -> int:
    """Calcula percentil com interpolação linear e arredondamento para inteiro."""
    if not valores_ordenados:
        return 0
    if len(valores_ordenados) == 1:
        return valores_ordenados[0]
    pos = (len(valores_ordenados) - 1) * (p / 100.0)
    baixo = int(pos)
    alto = min(baixo + 1, len(valores_ordenados) - 1)
    frac = pos - baixo
    delta = valores_ordenados[alto] - valores_ordenados[baixo]
    return round(valores_ordenados[baixo] + frac * delta)


def _proporcao(contagem: int, total: int) -> float:
    return round(contagem / total, 4) if total > 0 else 0.0


def _classificar_termino(enunciado: str) -> tuple[bool, bool]:
    """Retorna (termina_em_pergunta, termina_em_frase_incompleta)."""
    texto = enunciado.strip()
    if not texto:
        return False, False
    if _RX_PERGUNTA.search(texto):
        return True, False
    if _RX_INCOMPLETA_SINAL.search(texto) or not _RX_TERMINA_PONTO.search(texto):
        return False, True
    return False, False


def _extrair_abertura_3_palavras(enunciado: str) -> str | None:
    """Extrai estritamente as 3 primeiras palavras do enunciado, ou None."""
    tokens = [t.strip(_STRIP_TOKEN) for t in enunciado.strip().split()]
    palavras = [t for t in tokens if t]
    if len(palavras) < 3:
        return None
    return " ".join(palavras[:3])


def _eh_verdadeiro_falso(enunciado: str, alternativas: dict[str, str]) -> bool:
    if _RX_VF_TEXTO.search(enunciado):
        return True
    return any(_RX_VF_ALTERNATIVA.match(v) for v in alternativas.values())


def medir_conjunto(questoes: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Calcula todas as métricas de estilo de cobrança para uma sequência de questões."""
    total = len(questoes)
    if total == 0:
        return {
            "questoes": 0,
            "formato": None,
            "formatos_distribuicao": {"multipla_escolha": 0, "certo_errado": 0},
            "alternativas_distribuicao": {},
            "enunciado_mediana_chars": 0,
            "enunciado_p90_chars": 0,
            "alternativa_media_chars": 0,
            "com_texto_base": 0.0,
            "exceto": 0.0,
            "negativa": 0.0,
            "afirmativas_i_ii_iii": 0.0,
            "verdadeiro_falso": 0.0,
            "lacuna": 0.0,
            "caso_pratico": 0.0,
            "enunciado_termina_em": {"pergunta": 0.0, "frase_incompleta": 0.0},
            "palavra_de_comando": None,
            "palavras_de_comando_contagem": {k: 0 for k in _ORDEM_COMANDO},
            "aberturas_comuns": [],
        }

    alt_dist: Counter[int] = Counter()
    formatos: Counter[str] = Counter()
    comprimentos_enunc: list[int] = []
    comprimentos_alts: list[int] = []
    comandos: Counter[str] = Counter()
    aberturas_norm: Counter[str] = Counter()
    aberturas_forma: dict[str, Counter[str]] = {}

    n_texto_base = 0
    n_exceto = 0
    n_negativa = 0
    n_afirmativas = 0
    n_vf = 0
    n_lacuna = 0
    n_caso_pratico = 0
    n_pergunta = 0
    n_incompleta = 0

    for q in questoes:
        enunciado = str(q.get("enunciado") or "").strip()
        alts = _extrair_alternativas(q.get("alternativas"))
        texto_base = str(q.get("texto_base") or q.get("texto_associado") or "").strip()

        formato_q = _resolver_formato(q, alts)
        formatos[formato_q] += 1

        if alts and formato_q != "certo_errado":
            alt_dist[len(alts)] += 1
        comprimentos_alts.extend(len(v) for v in alts.values())
        comprimentos_enunc.append(len(enunciado))

        if texto_base:
            n_texto_base += 1
        if _RX_EXCETO.search(enunciado):
            n_exceto += 1
        if _RX_NEGATIVA.search(enunciado):
            n_negativa += 1
        if _RX_AFIRMATIVAS.search(enunciado):
            n_afirmativas += 1
        if _eh_verdadeiro_falso(enunciado, alts):
            n_vf += 1
        if _RX_LACUNA.search(enunciado):
            n_lacuna += 1
        if _RX_CASO_PRATICO.search(enunciado):
            n_caso_pratico += 1

        eh_pergunta, eh_incompleta = _classificar_termino(enunciado)
        if eh_pergunta:
            n_pergunta += 1
        if eh_incompleta:
            n_incompleta += 1

        for chave, rx in _RX_COMANDO.items():
            if rx.search(enunciado):
                comandos[chave] += 1

        abertura = _extrair_abertura_3_palavras(enunciado)
        if abertura:
            chave_ab = abertura.lower()
            aberturas_norm[chave_ab] += 1
            aberturas_forma.setdefault(chave_ab, Counter())[abertura] += 1

    ordenados = sorted(comprimentos_enunc)
    formato_predominante = (
        "certo_errado"
        if formatos["certo_errado"] > formatos["multipla_escolha"]
        else "multipla_escolha"
    )
    contagem_comandos = {k: comandos[k] for k in _ORDEM_COMANDO}
    max_comando = max(contagem_comandos.values())
    palavra_comando = (
        max(_ORDEM_COMANDO, key=lambda k: contagem_comandos[k]) if max_comando > 0 else None
    )
    aberturas_comuns = [
        aberturas_forma[chave].most_common(1)[0][0] for chave, _ in aberturas_norm.most_common(6)
    ]

    return {
        "questoes": total,
        "formato": formato_predominante,
        "formatos_distribuicao": {
            "multipla_escolha": formatos["multipla_escolha"],
            "certo_errado": formatos["certo_errado"],
        },
        "alternativas_distribuicao": dict(sorted(alt_dist.items())),
        "enunciado_mediana_chars": round(statistics.median(ordenados)),
        "enunciado_p90_chars": _percentil(ordenados, 90),
        "alternativa_media_chars": (
            round(sum(comprimentos_alts) / len(comprimentos_alts)) if comprimentos_alts else 0
        ),
        "com_texto_base": _proporcao(n_texto_base, total),
        "exceto": _proporcao(n_exceto, total),
        "negativa": _proporcao(n_negativa, total),
        "afirmativas_i_ii_iii": _proporcao(n_afirmativas, total),
        "verdadeiro_falso": _proporcao(n_vf, total),
        "lacuna": _proporcao(n_lacuna, total),
        "caso_pratico": _proporcao(n_caso_pratico, total),
        "enunciado_termina_em": {
            "pergunta": _proporcao(n_pergunta, total),
            "frase_incompleta": _proporcao(n_incompleta, total),
        },
        "palavra_de_comando": palavra_comando,
        "palavras_de_comando_contagem": contagem_comandos,
        "aberturas_comuns": aberturas_comuns,
    }


def medir_perfil(questoes: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Mede o perfil de cobrança no total e agrupado por grande área de matéria."""
    grupos: dict[str, list[Mapping[str, Any]]] = {g: [] for g in GRUPOS_MATERIA}
    for q in questoes:
        grupo = classificar_grupo_materia(q.get("materia"))
        grupos[grupo].append(q)

    por_grupo = {
        grupo: medir_conjunto(itens) for grupo, itens in grupos.items() if len(itens) > 0
    }
    return {
        "total": medir_conjunto(questoes),
        "por_grupo": por_grupo,
    }


def _gerar_aviso_amostra(
    total_questoes: int,
    grupos_distribuicao: Mapping[str, int],
    fontes: Mapping[str, int],
) -> str | None:
    """Gera aviso quando um grupo passa de 60% ou agregadores passam de 80%."""
    if total_questoes <= 0:
        return None

    motivos: list[str] = []
    if grupos_distribuicao:
        maior_grupo, maior_qtd = max(grupos_distribuicao.items(), key=lambda par: par[1])
        if maior_qtd / total_questoes > 0.60:
            pct_grupo = round((maior_qtd / total_questoes) * 100)
            motivos.append(f"{pct_grupo}% em '{maior_grupo}'")

    n_agregador = sum(
        qtd for nome, qtd in fontes.items() if nome.lower() in _FONTES_AGREGADOR
    )
    if n_agregador / total_questoes > 0.80:
        pct_agreg = round((n_agregador / total_questoes) * 100)
        motivos.append(f"{pct_agreg}% de agregadores")

    if not motivos:
        return None
    detalhe = " e ".join(motivos)
    return (
        f"Perfil reflete a amostra do acervo ({detalhe}) "
        "e pode não representar a banca inteira."
    )


def montar_documento_perfil(
    slug: str,
    questoes: Sequence[Mapping[str, Any]],
    medidas: Mapping[str, Any],
) -> dict[str, Any]:
    """Estrutura o dicionário pronto para serialização YAML no formato de cobrança."""
    total = medidas["total"]
    fontes = Counter(str(q["fonte"]).strip() for q in questoes if q.get("fonte"))
    anos = [
        int(q["ano"])
        for q in questoes
        if isinstance(q.get("ano"), int) and 1980 <= int(q["ano"]) <= 2100
    ]
    grupos_distribuicao = {
        grupo: dados["questoes"] for grupo, dados in medidas["por_grupo"].items()
    }
    aviso_amostra = _gerar_aviso_amostra(total["questoes"], grupos_distribuicao, fontes)

    alt_dist = total["alternativas_distribuicao"]
    if total["formato"] == "certo_errado":
        tipo_predominante = "Certo/Errado"
    elif alt_dist:
        qtd_pred = max(alt_dist.items(), key=lambda par: par[1])[0]
        tipo_predominante = f"Múltipla escolha, {qtd_pred} alternativas"
    else:
        tipo_predominante = "Múltipla escolha"

    return {
        slug: {
            "nome_banca": NOMES_OFICIAIS_BANCA.get(slug, slug.upper()),
            "fonte_do_perfil": {
                "questoes": total["questoes"],
                "fontes": dict(sorted(fontes.items())),
                "grupos_distribuicao": grupos_distribuicao,
                "anos_min": min(anos) if anos else None,
                "anos_max": max(anos) if anos else None,
                "aviso_amostra": aviso_amostra,
            },
            "caracteristicas_prova": {
                "tipo_predominante": tipo_predominante,
                "formato": total["formato"],
                "formatos_distribuicao": total["formatos_distribuicao"],
                "alternativas_distribuicao": alt_dist,
                "usa_exceto": total["exceto"] > 0,
                "exceto": total["exceto"],
                "palavra_de_comando": total["palavra_de_comando"],
                "palavras_de_comando_contagem": total["palavras_de_comando_contagem"],
                "enunciado_mediana_chars": total["enunciado_mediana_chars"],
                "enunciado_p90_chars": total["enunciado_p90_chars"],
                "alternativa_media_chars": total["alternativa_media_chars"],
                "com_texto_base": total["com_texto_base"],
                "negativa": total["negativa"],
                "afirmativas_i_ii_iii": total["afirmativas_i_ii_iii"],
                "verdadeiro_falso": total["verdadeiro_falso"],
                "lacuna": total["lacuna"],
                "caso_pratico": total["caso_pratico"],
                "enunciado_termina_em": total["enunciado_termina_em"],
                "aberturas_comuns": total["aberturas_comuns"],
            },
            "estilo_cobranca": medidas["por_grupo"],
        }
    }
