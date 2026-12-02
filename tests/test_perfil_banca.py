"""Testes unitários das funções puras de scripts/perfil_banca.py com questões inventadas."""

from __future__ import annotations

import json

import pytest

from scripts.perfil_banca import (
    classificar_grupo_materia,
    medir_conjunto,
    medir_perfil,
    montar_documento_perfil,
    normalizar_slug_banca,
    variantes_banca,
)


def _alts(n: int = 5, texto: str = "Opção fictícia") -> dict[str, str]:
    return {chr(65 + i): f"{texto} {i + 1}" for i in range(n)}


def test_classificar_grupo_materia() -> None:
    assert classificar_grupo_materia("Língua Portuguesa") == "lingua_portuguesa"
    assert classificar_grupo_materia("Português Instrumental") == "lingua_portuguesa"
    assert classificar_grupo_materia("Matemática Financeira") == "matematica_raciocinio"
    assert classificar_grupo_materia("Raciocínio Lógico") == "matematica_raciocinio"
    assert classificar_grupo_materia("RLM") == "matematica_raciocinio"
    assert classificar_grupo_materia("Noções de Informática") == "informatica"
    assert classificar_grupo_materia("Banco de Dados") == "informatica"
    assert classificar_grupo_materia("Direito Administrativo") == "direito"
    assert classificar_grupo_materia("Legislação Especial") == "direito"
    assert classificar_grupo_materia("Administração Pública") == "conhecimentos_especificos"
    assert classificar_grupo_materia("Contabilidade Geral") == "conhecimentos_especificos"
    assert classificar_grupo_materia(None) == "conhecimentos_especificos"


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("CESPE / CEBRASPE", "cebraspe"),
        ("CEBRASPE", "cebraspe"),
        ("FGV", "fgv"),
        ("FGV CONHECIMENTO", "fgv"),
        ("FGV CONCURSOS", "fgv"),
        ("FUNDAÇÃO GETULIO VARGAS FGV", "fgv"),
        ("VUNESP", "vunesp"),
        ("FUNDAÇÃO VUNESP", "vunesp"),
        ("INSTITUTO CONSULPLAN", "consulplan"),
        ("CONSULPLAN", "consulplan"),
        ("QUADRIX", "quadrix"),
        ("INSTITUTO QUADRIX", "quadrix"),
        ("INSTITUTO AOCP", "aocp"),
        ("AOCP", "aocp"),
        ("ACCESS", "access"),
        ("INSTITUTO ACCESS", "access"),
        ("OBJETIVA CONCURSOS", "objetiva"),
        ("OBJETIVA", "objetiva"),
        ("OBJETIVA INSTITUTO", "objetiva"),
        ("AVANÇA SP", "avanca_sp"),
        ("AVANÇASP", "avanca_sp"),
        ("LEGALLE CONCURSOS", "legalle"),
        ("INSTITUTO LEGALLE", "legalle"),
        ("FUNDEP", "fundep"),
        ("FUNDEP (GESTÃO DE CONCURSOS)", "fundep"),
        ("FCC", "fcc"),
        ("CESGRANRIO", "cesgranrio"),
        ("IBFC", "ibfc"),
        ("IADES", "iades"),
        ("FUNDATEC", "fundatec"),
        ("IDECAN", "idecan"),
        ("SELECON", "selecon"),
        ("IBADE", "ibade"),
        ("FEPESE", "fepese"),
        ("FAURGS", "faurgs"),
        ("IDIB", "idib"),
        ("FUMARC", "fumarc"),
    ],
)
def test_aliases_banca(entrada: str, esperado: str) -> None:
    assert normalizar_slug_banca(entrada) == esperado
    variantes = variantes_banca(esperado)
    assert entrada.lower() in variantes


def test_alias_banca_desconhecida() -> None:
    assert normalizar_slug_banca("Banca Inexistente XYZ") is None
    with pytest.raises(ValueError):
        variantes_banca("banca_inexistente")


def test_medir_perfil_lista_vazia() -> None:
    resultado = medir_perfil([])
    assert resultado["total"]["questoes"] == 0
    assert resultado["total"]["formato"] is None
    assert resultado["total"]["aberturas_comuns"] == []
    assert resultado["por_grupo"] == {}


def test_mediana_e_p90_enunciado_e_media_alternativas() -> None:
    questoes = [
        {
            "materia": "Matemática",
            "enunciado": "x" * (10 * i),
            "alternativas": {"A": "1234", "B": "123456"},  # média 5 chars
        }
        for i in range(1, 11)
    ]
    medidas = medir_conjunto(questoes)
    assert medidas["enunciado_mediana_chars"] == 55
    assert medidas["enunciado_p90_chars"] == 91
    assert medidas["alternativa_media_chars"] == 5


def test_medir_perfil_multipla_escolha_e_grupos() -> None:
    questoes = [
        {
            "materia": "Português",
            "enunciado": "De acordo com o trecho fictício, assinale a opção INCORRETA:",
            "alternativas": _alts(5),
            "texto_base": "Texto inventado secreto_texto_base_nao_vazar.",
        },
        {
            "materia": "Língua Portuguesa",
            "enunciado": (
                "Preencha corretamente a lacuna ____ na frase inventada sobre sintaxe?"
            ),
            "alternativas": _alts(5),
        },
        {
            "materia": "Matemática e Raciocínio Lógico",
            "enunciado": "Qual é o resultado da sequência numérica fictícia apresentada?",
            "alternativas": _alts(4),
        },
        {
            "materia": "Noções de Informática",
            "enunciado": (
                "Sobre sistemas operacionais fictícios, marque a opção que contém EXCETO."
            ),
            "alternativas": _alts(5),
        },
        {
            "materia": "Direito Administrativo",
            "enunciado": (
                "Considere que Maria solicitou acesso ao processo.\n"
                "I. Primeiro ponto.\n"
                "II. Segundo ponto.\n"
                "Assinale a opção correta."
            ),
            "alternativas": _alts(5),
        },
        {
            "materia": "Direito Constitucional",
            "enunciado": (
                "Marque (V) ou (F) para as proposições fictícias e assinale a alternativa:"
            ),
            "alternativas": {
                "A": "V, F, V",
                "B": "F, V, F",
                "C": "V, V, F",
                "D": "F, F, V",
            },
        },
        {
            "materia": "Contabilidade Geral",
            "enunciado": (
                "De acordo com a norma fictícia, NÃO se aplica o dispositivo ao caso."
            ),
            "alternativas": _alts(5),
        },
        {
            "materia": "Administração Pública",
            "enunciado": (
                "Sobre gestão fictícia, não há exceção e exceto este caso tudo segue igual."
            ),
            "alternativas": _alts(5),
        },
    ]

    perfil = medir_perfil(questoes)
    total = perfil["total"]
    assert total["questoes"] == 8
    assert total["formato"] == "multipla_escolha"
    assert total["alternativas_distribuicao"] == {4: 2, 5: 6}
    assert total["com_texto_base"] == 0.125
    assert total["exceto"] == 0.125
    assert total["negativa"] == 0.25
    assert total["afirmativas_i_ii_iii"] == 0.125
    assert total["verdadeiro_falso"] == 0.125
    assert total["lacuna"] == 0.125
    assert total["caso_pratico"] == 0.125
    assert total["enunciado_termina_em"] == {"pergunta": 0.25, "frase_incompleta": 0.25}
    assert total["palavra_de_comando"] == "opção"
    assert total["palavras_de_comando_contagem"] == {
        "opção": 3,
        "alternativa": 1,
        "assertiva": 0,
        "item": 0,
    }

    grupos = perfil["por_grupo"]
    assert set(grupos.keys()) == {
        "lingua_portuguesa",
        "matematica_raciocinio",
        "informatica",
        "direito",
        "conhecimentos_especificos",
    }
    assert grupos["lingua_portuguesa"]["questoes"] == 2
    assert grupos["matematica_raciocinio"]["questoes"] == 1
    assert grupos["informatica"]["questoes"] == 1
    assert grupos["direito"]["questoes"] == 2
    assert grupos["conhecimentos_especificos"]["questoes"] == 2

    serializado = json.dumps(perfil, ensure_ascii=False)
    assert "secreto_texto_base_nao_vazar" not in serializado
    assert "Opção fictícia" not in serializado
    assert "solicitou acesso ao processo" not in serializado


def test_formato_certo_errado_por_2_alternativas_ou_rotulos() -> None:
    questoes = [
        {
            "materia": "Direito Penal",
            "enunciado": "Julgue o item fictício a seguir sobre tipicidade.",
            "alternativas": {"C": "Certo", "E": "Errado"},
        },
        {
            "materia": "Direito Penal",
            "enunciado": "Analise a assertiva fictícia sobre concurso de pessoas.",
            "alternativas": {"A": "Sim", "B": "Não"},
        },
        {
            "materia": "Direito Penal",
            "enunciado": "Julgue o item inventado referente ao princípio da legalidade.",
            "alternativas": {"C": "Certo"},
        },
    ]
    medidas = medir_conjunto(questoes)
    assert medidas["formato"] == "certo_errado"
    assert medidas["formatos_distribuicao"] == {"multipla_escolha": 0, "certo_errado": 3}
    assert medidas["alternativas_distribuicao"] == {}
    assert medidas["palavra_de_comando"] == "item"


def test_aberturas_comuns_limite_6_e_sem_texto_alem_de_3_palavras() -> None:
    enunciados = [
        "Assinale a opção marcador_proibido_1.",
        "assinale a opção marcador_proibido_2.",
        "Assinale a opção marcador_proibido_3.",
        "De acordo com marcador_proibido_4.",
        "De acordo com marcador_proibido_5.",
        "Considere a seguinte marcador_proibido_6.",
        "Considere a seguinte marcador_proibido_7.",
        "No que tange marcador_proibido_8.",
        "No que tange marcador_proibido_9.",
        "Em relação ao marcador_proibido_10.",
        "Em relação ao marcador_proibido_11.",
        "Com base na marcador_proibido_12.",
        "Com base na marcador_proibido_13.",
        "Abertura rara unica marcador_proibido_14.",
    ]
    questoes = [
        {"materia": "Geral", "enunciado": en, "alternativas": _alts(4)} for en in enunciados
    ]
    medidas = medir_conjunto(questoes)
    aberturas = medidas["aberturas_comuns"]
    assert len(aberturas) == 6
    assert aberturas[0].lower() == "assinale a opção"
    assert "Abertura rara unica" not in aberturas
    for abertura in aberturas:
        assert len(abertura.split()) == 3
    assert "marcador_proibido" not in json.dumps(medidas, ensure_ascii=False)


def test_montar_documento_perfil() -> None:
    questoes = [
        {
            "materia": "Português",
            "enunciado": "Assinale a alternativa correta.",
            "alternativas": _alts(4),
            "fonte": "qconcursos",
            "ano": 2022,
        },
        {
            "materia": "Informática",
            "enunciado": "Assinale a alternativa incorreta.",
            "alternativas": _alts(4),
            "fonte": "pci",
            "ano": 2024,
        },
    ]
    medidas = medir_perfil(questoes)
    doc = montar_documento_perfil("vunesp", questoes, medidas)

    assert "vunesp" in doc
    banca_doc = doc["vunesp"]
    assert banca_doc["nome_banca"] == "Fundação VUNESP"
    assert banca_doc["fonte_do_perfil"]["questoes"] == 2
    assert banca_doc["fonte_do_perfil"]["fontes"] == {"pci": 1, "qconcursos": 1}
    assert banca_doc["fonte_do_perfil"]["grupos_distribuicao"] == {
        "lingua_portuguesa": 1,
        "informatica": 1,
    }
    assert banca_doc["fonte_do_perfil"]["anos_min"] == 2022
    assert banca_doc["fonte_do_perfil"]["anos_max"] == 2024
    aviso = banca_doc["fonte_do_perfil"]["aviso_amostra"]
    assert isinstance(aviso, str) and "amostra" in aviso and "banca inteira" in aviso
    assert "caracteristicas_prova" in banca_doc
    assert "estilo_cobranca" in banca_doc
    assert banca_doc["caracteristicas_prova"]["palavra_de_comando"] == "alternativa"


def test_formato_coluna_e_chave_vazia_certo_errado() -> None:
    questoes = [
        {
            "materia": "Direito Constitucional",
            "enunciado": "Julgue o item fictício sobre direitos fundamentais.",
            "alternativas": {"": "Errado"},
            "formato": "certo_errado",
            "fonte": "oficial",
        },
        {
            "materia": "Direito Constitucional",
            "enunciado": "Julgue o item fictício sem coluna formato preenchida.",
            "alternativas": {"": "Errado"},
            "formato": None,
            "fonte": "oficial",
        },
        {
            "materia": "Português",
            "enunciado": "Julgue o item inventado com formato explícito certo_errado.",
            "alternativas": {"A": "Alpha", "B": "Beta", "C": "Gama", "D": "Delta"},
            "formato": "certo_errado",
            "fonte": "oficial",
        },
        {
            "materia": "Informática",
            "enunciado": "Assinale a alternativa fictícia de múltipla escolha.",
            "alternativas": _alts(5),
            "formato": "multipla_escolha",
            "fonte": "oficial",
        },
        {
            "materia": "Matemática",
            "enunciado": "Escolha a opção fictícia correta com 2 alternativas explícitas.",
            "alternativas": {"A": "Verdadeiro ponto", "B": "Falso ponto"},
            "formato": "multipla_escolha",
            "fonte": "oficial",
        },
    ]
    medidas = medir_perfil(questoes)
    total = medidas["total"]
    assert total["formato"] == "certo_errado"
    assert total["formatos_distribuicao"] == {"multipla_escolha": 2, "certo_errado": 3}
    assert total["alternativas_distribuicao"] == {2: 1, 5: 1}

    doc = montar_documento_perfil("cebraspe", questoes, medidas)
    assert doc["cebraspe"]["caracteristicas_prova"]["tipo_predominante"] == "Certo/Errado"


def test_afirmativas_inline_e_nao_falso_positivo() -> None:
    positivas = [
        "Analise as assertivas: I. Primeiro item fictício. II. Segundo item fictício.",
        "Julgue os itens I - Primeira afirmação II - Segunda afirmação.",
        "Considere as proposições: I – primeira regra; II — segunda regra.",
        "Assinale a correta: I) primeiro enunciado II) segundo enunciado.",
        "Avalie as declarações (I) item inicial (II) item seguinte e marque.",
    ]
    negativas = [
        "Paciente apresenta lesão fictícia de grau II. Indique a conduta.",
        "Conforme o inciso II do dispositivo inventado, aplica-se a regra.",
        "No capítulo I e no capítulo II constam os critérios fictícios.",
        "III. Afirmação isolada sem marcadores anteriores.",
        "Consulte o padrão I-A e o padrão II-B na tabela imaginária.",
        "Queimadura de grau I. Queimadura de grau II. Conduta inicial.",
    ]

    med_pos = medir_conjunto(
        [{"materia": "Geral", "enunciado": en, "alternativas": _alts(4)} for en in positivas]
    )
    assert med_pos["afirmativas_i_ii_iii"] == 1.0

    med_neg = medir_conjunto(
        [{"materia": "Geral", "enunciado": en, "alternativas": _alts(4)} for en in negativas]
    )
    assert med_neg["afirmativas_i_ii_iii"] == 0.0


def test_representatividade_aviso_amostra_e_distribuicao_grupos() -> None:
    questoes_equilibradas = [
        {
            "materia": mat,
            "enunciado": "Assinale a alternativa fictícia.",
            "alternativas": _alts(5),
            "fonte": fonte,
        }
        for mat, fonte in [
            ("Português", "oficial"),
            ("Matemática", "oficial"),
            ("Informática", "pci"),
            ("Direito Penal", "qconcursos"),
            ("Contabilidade", "pci"),
        ]
    ]
    doc_ok = montar_documento_perfil(
        "fgv", questoes_equilibradas, medir_perfil(questoes_equilibradas)
    )
    fonte_ok = doc_ok["fgv"]["fonte_do_perfil"]
    assert fonte_ok["grupos_distribuicao"] == {
        "lingua_portuguesa": 1,
        "matematica_raciocinio": 1,
        "informatica": 1,
        "direito": 1,
        "conhecimentos_especificos": 1,
    }
    assert fonte_ok["aviso_amostra"] is None

    questoes_limite = [
        {
            "materia": "Direito Civil" if i < 6 else "Português",
            "enunciado": "Assinale a alternativa fictícia.",
            "alternativas": _alts(4),
            "fonte": "qconcursos" if i < 8 else "oficial",
        }
        for i in range(10)
    ]
    doc_limite = montar_documento_perfil(
        "fcc", questoes_limite, medir_perfil(questoes_limite)
    )
    assert doc_limite["fcc"]["fonte_do_perfil"]["aviso_amostra"] is None

    questoes_desbalanceadas = [
        {
            "materia": "Direito Administrativo" if i < 4 else "Português",
            "enunciado": "Assinale a alternativa fictícia.",
            "alternativas": _alts(4),
            "fonte": "oficial",
        }
        for i in range(5)
    ]
    doc_aviso = montar_documento_perfil(
        "vunesp", questoes_desbalanceadas, medir_perfil(questoes_desbalanceadas)
    )
    fonte_aviso = doc_aviso["vunesp"]["fonte_do_perfil"]
    assert fonte_aviso["grupos_distribuicao"] == {
        "lingua_portuguesa": 1,
        "direito": 4,
    }
    aviso = fonte_aviso["aviso_amostra"]
    assert isinstance(aviso, str)
    assert "amostra" in aviso
    assert "banca inteira" in aviso
