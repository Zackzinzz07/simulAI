"""Testes para configuração e aplicação de layout visual por banca."""

from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest
import yaml

from simulados.estilos.cesgranrio import EstiloCesgranrio
from simulados.estilos.consulplan import EstiloConsulplan
from simulados.estilos.ibade import EstiloIBADE
from simulados.estilos.ibfc import EstiloIBFC
from simulados.estilos.layout import (
    LAYOUT_PADRAO,
    LayoutConfig,
    desenhar_cabecalho_linha,
    desenhar_divisor_colunas,
    desenhar_rodape_pagina,
    eh_numeracao_linha_propria,
    formatar_letra_alternativa,
    formatar_numeracao_questao,
    ler_layout,
)
from simulados.estilos.universal import EstiloMultiplaEscolha

PASTA_CONFIGS = Path(__file__).resolve().parent.parent / "configuracoes_bancas"


class _SpyCanvas:
    """Canvas mínimo para registrar chamadas de texto, linhas e elipses."""

    def __init__(self) -> None:
        self.strings: List[Tuple[float, float, str]] = []
        self.lines: List[Tuple[float, float, float, float]] = []
        self.ellipses: List[Tuple[float, float, float, float]] = []

    def setFont(self, fonte: str, tamanho: float) -> None:
        pass

    def setFillColor(self, cor: Any) -> None:
        pass

    def setStrokeColor(self, cor: Any) -> None:
        pass

    def setLineWidth(self, largura: float) -> None:
        pass

    def drawString(self, x: float, y: float, texto: str) -> None:
        self.strings.append((x, y, texto))

    def line(self, x1: float, y1: float, x2: float, y2: float) -> None:
        self.lines.append((x1, y1, x2, y2))

    def ellipse(
        self, x1: float, y1: float, x2: float, y2: float, stroke: int = 1, fill: int = 0
    ) -> None:
        self.ellipses.append((x1, y1, x2, y2))


def _carregar_banca_yaml(nome_arquivo: str) -> Dict[str, Any]:
    caminho = PASTA_CONFIGS / nome_arquivo
    with open(caminho, "r", encoding="utf-8") as f:
        dados = yaml.safe_load(f)
    return next(iter(dados.values()))


def _questao_exemplo(numero: int = 1) -> Dict[str, Any]:
    return {
        "numero": numero,
        "enunciado": "Assinale a alternativa correta sobre direito administrativo.",
        "opcoes": [
            {"letra": "A", "texto": "Primeira opção."},
            {"letra": "B", "texto": "Segunda opção."},
        ],
        "banca": "Banca Teste",
        "ano": 2026,
    }


@pytest.mark.parametrize(
    ("formato", "numero", "esperado", "linha_propria"),
    [
        ("QUESTAO_N", 1, "QUESTÃO 1.", False),
        ("Questao_N", 3, "Questão 3", True),
        ("N.", 7, "7.", False),
        ("N)", 12, "12)", False),
        ("N", 5, "5", True),
    ],
)
def test_formatar_numeracao_questao_todos_valores(
    formato: str, numero: int, esperado: str, linha_propria: bool
) -> None:
    assert formatar_numeracao_questao(numero, formato) == esperado
    assert eh_numeracao_linha_propria(formato) is linha_propria


@pytest.mark.parametrize(
    ("formato", "letra_entrada", "esperado"),
    [
        ("(A)", "A", "(A)"),
        ("(A)", "b", "(B)"),
        ("A)", "C", "C)"),
        ("a)", "D", "d)"),
        ("A", "e", "E"),
    ],
)
def test_formatar_letra_alternativa_todos_valores(
    formato: str, letra_entrada: str, esperado: str
) -> None:
    assert formatar_letra_alternativa(letra_entrada, formato) == esperado


def test_layout_valores_invalidos_levantam_value_error() -> None:
    with pytest.raises(ValueError):
        formatar_numeracao_questao(1, "INVALIDO")
    with pytest.raises(ValueError):
        formatar_letra_alternativa("A", "[A]")
    with pytest.raises(ValueError):
        ler_layout({"layout": {"divisor_colunas": "tracejado"}})


def test_yaml_sem_layout_mantem_padrao_atual() -> None:
    config_legado: Dict[str, Any] = {
        "nome_oficial": "Banca Sem Layout",
        "estilo_visual": {
            "fonte_titulo": "Helvetica 11pt",
            "fonte_corpo": "Helvetica 8.5pt",
            "divisor_colunas": "Linha vertical continua (0.5pt)",
        },
        "caracteristicas_prova": {"tipo_predominante": "Múltipla Escolha"},
        "estrutura_disciplinas_padrao": [],
    }
    assert ler_layout(config_legado["estilo_visual"]) == LAYOUT_PADRAO

    estilo = EstiloMultiplaEscolha(config_legado)
    assert estilo.layout == LayoutConfig(
        numeracao="QUESTAO_N",
        letras="(A)",
        divisor_colunas="nenhum",
        cabecalho_linha="simples",
        rodape_pagina="direita",
    )

    canvas_spy = _SpyCanvas()
    estilo.desenhar_questao(canvas_spy, _questao_exemplo(1), 20.0, 700.0, 220.0)
    textos = [t for _, _, t in canvas_spy.strings]
    assert "QUESTÃO 1. " in textos
    assert "(A) " in textos


def test_todas_as_bancas_carregam_layout_valido() -> None:
    arquivos = [
        "aocp.yaml",
        "cebraspe.yaml",
        "fgv.yaml",
        "iades.yaml",
        "cesgranrio.yaml",
        "ibfc.yaml",
        "ibade.yaml",
        "consulplan.yaml",
    ]
    for arq in arquivos:
        cfg = _carregar_banca_yaml(arq)
        assert "layout" in cfg["estilo_visual"], f"Faltou layout em {arq}"
        layout_cfg = ler_layout(cfg["estilo_visual"])
        assert isinstance(layout_cfg, LayoutConfig)


def test_bancas_diferentes_produzem_configuracoes_e_rotulos_diferentes() -> None:
    cfg_ibfc = _carregar_banca_yaml("ibfc.yaml")
    cfg_cesgranrio = _carregar_banca_yaml("cesgranrio.yaml")
    cfg_consulplan = _carregar_banca_yaml("consulplan.yaml")
    cfg_ibade = _carregar_banca_yaml("ibade.yaml")

    estilo_ibfc = EstiloIBFC(cfg_ibfc)
    estilo_cesgranrio = EstiloCesgranrio(cfg_cesgranrio)
    estilo_consulplan = EstiloConsulplan(cfg_consulplan)
    estilo_ibade = EstiloIBADE(cfg_ibade)

    assert len({estilo_ibfc.layout, estilo_cesgranrio.layout, estilo_consulplan.layout}) == 3

    assert estilo_ibfc.layout == LayoutConfig(
        numeracao="N)",
        letras="a)",
        divisor_colunas="linha",
        cabecalho_linha="simples",
        rodape_pagina="direita",
    )
    assert estilo_cesgranrio.layout == LayoutConfig(
        numeracao="N",
        letras="(A)",
        divisor_colunas="linha_dupla",
        cabecalho_linha="dupla",
        rodape_pagina="centro_elipse",
    )
    assert estilo_consulplan.layout == LayoutConfig(
        numeracao="N.",
        letras="A)",
        divisor_colunas="nenhum",
        cabecalho_linha="nenhuma",
        rodape_pagina="direita",
    )
    assert estilo_ibade.layout.numeracao == "Questao_N"
    assert estilo_ibade.layout.letras == "(A)"

    q = _questao_exemplo(2)
    c_ibfc, c_cesg, c_cons, c_ibade = _SpyCanvas(), _SpyCanvas(), _SpyCanvas(), _SpyCanvas()
    estilo_ibfc.desenhar_questao(c_ibfc, q, 20.0, 700.0, 220.0)
    estilo_cesgranrio.desenhar_questao(c_cesg, q, 20.0, 700.0, 220.0)
    estilo_consulplan.desenhar_questao(c_cons, q, 20.0, 700.0, 220.0)
    estilo_ibade.desenhar_questao(c_ibade, q, 20.0, 700.0, 220.0)

    assert "2) " in [t for _, _, t in c_ibfc.strings]
    assert "a) " in [t for _, _, t in c_ibfc.strings]
    assert "2" in [t for _, _, t in c_cesg.strings]
    assert "(A) " in [t for _, _, t in c_cesg.strings]
    assert "2. " in [t for _, _, t in c_cons.strings]
    assert "A) " in [t for _, _, t in c_cons.strings]
    assert "Questão 2" in [t for _, _, t in c_ibade.strings]


def test_altura_questao_inclui_linha_extra_quando_numeracao_em_linha_propria() -> None:
    cfg_inline = _carregar_banca_yaml("consulplan.yaml")
    cfg_linha_propria = _carregar_banca_yaml("ibade.yaml")
    # Enunciado curto: cabe numa linha com ou sem o prefixo "1.", então a única
    # diferença de altura é a linha própria do "Questão 1".
    q = {**_questao_exemplo(1), "enunciado": "Assinale a correta."}

    alt_inline = EstiloConsulplan(cfg_inline).calcular_altura_questao(q, 220.0)
    alt_propria = EstiloIBADE(cfg_linha_propria).calcular_altura_questao(q, 220.0)
    assert alt_propria > alt_inline


def test_desenho_divisor_cabecalho_e_rodape() -> None:
    c_div = _SpyCanvas()
    desenhar_divisor_colunas(c_div, 300.0, 750.0, 50.0, "nenhum")
    assert len(c_div.lines) == 0
    desenhar_divisor_colunas(c_div, 300.0, 750.0, 50.0, "linha")
    assert len(c_div.lines) == 1
    desenhar_divisor_colunas(c_div, 300.0, 750.0, 50.0, "linha_dupla")
    assert len(c_div.lines) == 3

    c_cab = _SpyCanvas()
    desenhar_cabecalho_linha(c_cab, 25.0, 570.0, 780.0, "nenhuma")
    assert len(c_cab.lines) == 0
    desenhar_cabecalho_linha(c_cab, 25.0, 570.0, 780.0, "simples")
    assert len(c_cab.lines) == 1
    desenhar_cabecalho_linha(c_cab, 25.0, 570.0, 780.0, "dupla")
    assert len(c_cab.lines) == 3

    c_rod_dir = _SpyCanvas()
    desenhar_rodape_pagina(c_rod_dir, 4, 25.0, 570.0, "direita")
    assert c_rod_dir.strings[0][2] == "4"
    assert c_rod_dir.strings[0][0] > 500.0

    c_rod_centro = _SpyCanvas()
    desenhar_rodape_pagina(c_rod_centro, 4, 25.0, 570.0, "centro")
    assert c_rod_centro.strings[0][2] == "- 4 -"
    assert 250.0 < c_rod_centro.strings[0][0] < 320.0

    c_rod_elipse = _SpyCanvas()
    desenhar_rodape_pagina(c_rod_elipse, 4, 25.0, 570.0, "centro_elipse")
    assert len(c_rod_elipse.ellipses) == 1
    assert len(c_rod_elipse.lines) == 4
    assert c_rod_elipse.strings[0][2] == "4"
