"""Leitura e aplicação de campos estruturados de layout por banca.

Lê a chave opcional `estilo_visual.layout` dos YAMLs de banca e fornece
funções pequenas e puras para formatar numeração de questões, letras de
alternativas e desenhar divisor de colunas, linha de cabeçalho e rodapé.

Quando `layout` (ou qualquer um de seus campos) estiver ausente, aplica os
valores padrão idênticos ao comportamento original do motor universal.
"""

from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics

NUMERACOES_VALIDAS: Tuple[str, ...] = ("QUESTAO_N", "Questao_N", "N.", "N)", "N")
LETRAS_VALIDAS: Tuple[str, ...] = ("(A)", "A)", "a)", "A")
DIVISORES_VALIDOS: Tuple[str, ...] = ("nenhum", "linha", "linha_dupla")
CABECALHOS_VALIDOS: Tuple[str, ...] = ("nenhuma", "simples", "dupla")
RODAPES_VALIDOS: Tuple[str, ...] = ("direita", "centro", "centro_elipse")

COR_TEXTO_PADRAO = colors.HexColor("#111111")
COR_LINHA_PADRAO = colors.HexColor("#333333")
COR_LINHA_SUAVE = colors.HexColor("#888888")
COR_RODAPE_PADRAO = colors.HexColor("#666666")
COR_ELIPSE_FUNDO = colors.HexColor("#d1d5db")


@dataclass(frozen=True)
class LayoutConfig:
    """Configuração estruturada de layout de página e questão."""

    numeracao: str = "QUESTAO_N"
    letras: str = "(A)"
    divisor_colunas: str = "nenhum"
    cabecalho_linha: str = "simples"
    rodape_pagina: str = "direita"


LAYOUT_PADRAO = LayoutConfig()


def _validar_campo(nome: str, valor: Any, validos: Tuple[str, ...], padrao: str) -> str:
    """Valida um campo fechado de layout, usando `padrao` quando ausente."""
    if valor is None:
        return padrao
    if valor not in validos:
        opcoes = ", ".join(validos)
        raise ValueError(f"Valor inválido para layout.{nome}: {valor!r}. Esperado: {opcoes}")
    return str(valor)


def ler_layout(estilo_visual: Optional[Dict[str, Any]]) -> LayoutConfig:
    """Extrai e valida `estilo_visual['layout']` com fallback para `LAYOUT_PADRAO`."""
    if not isinstance(estilo_visual, dict):
        return LAYOUT_PADRAO
    raw = estilo_visual.get("layout")
    if not isinstance(raw, dict):
        return LAYOUT_PADRAO

    return LayoutConfig(
        numeracao=_validar_campo(
            "numeracao", raw.get("numeracao"), NUMERACOES_VALIDAS, LAYOUT_PADRAO.numeracao
        ),
        letras=_validar_campo("letras", raw.get("letras"), LETRAS_VALIDAS, LAYOUT_PADRAO.letras),
        divisor_colunas=_validar_campo(
            "divisor_colunas",
            raw.get("divisor_colunas"),
            DIVISORES_VALIDOS,
            LAYOUT_PADRAO.divisor_colunas,
        ),
        cabecalho_linha=_validar_campo(
            "cabecalho_linha",
            raw.get("cabecalho_linha"),
            CABECALHOS_VALIDOS,
            LAYOUT_PADRAO.cabecalho_linha,
        ),
        rodape_pagina=_validar_campo(
            "rodape_pagina",
            raw.get("rodape_pagina"),
            RODAPES_VALIDOS,
            LAYOUT_PADRAO.rodape_pagina,
        ),
    )


def eh_numeracao_linha_propria(numeracao: str) -> bool:
    """Retorna True quando o rótulo da questão ocupa uma linha própria acima do enunciado."""
    _validar_campo("numeracao", numeracao, NUMERACOES_VALIDAS, LAYOUT_PADRAO.numeracao)
    return numeracao in ("Questao_N", "N")


def formatar_numeracao_questao(numero: int, numeracao: str = "QUESTAO_N") -> str:
    """Formata o rótulo da questão conforme o estilo de numeração da banca."""
    _validar_campo("numeracao", numeracao, NUMERACOES_VALIDAS, LAYOUT_PADRAO.numeracao)
    formatos = {
        "QUESTAO_N": f"QUESTÃO {numero}.",
        "Questao_N": f"Questão {numero}",
        "N.": f"{numero}.",
        "N)": f"{numero})",
        "N": f"{numero}",
    }
    return formatos[numeracao]


def formatar_letra_alternativa(letra: str, formato: str = "(A)") -> str:
    """Formata o rótulo da alternativa conforme o estilo de letras da banca."""
    _validar_campo("letras", formato, LETRAS_VALIDAS, LAYOUT_PADRAO.letras)
    limpa = str(letra).strip()
    if not limpa:
        return ""
    formatos = {
        "(A)": f"({limpa.upper()})",
        "A)": f"{limpa.upper()})",
        "a)": f"{limpa.lower()})",
        "A": limpa.upper(),
    }
    return formatos[formato]


def _largura_texto(texto: str, fonte: str, tamanho: float) -> float:
    """Mede largura de texto via pdfmetrics com fallback seguro."""
    if not texto:
        return 0.0
    try:
        return float(pdfmetrics.stringWidth(texto, fonte, tamanho))
    except Exception:
        return float(len(texto)) * (tamanho * 0.52)


def desenhar_divisor_colunas(
    canvas_obj: Any,
    x_centro: float,
    y_topo: float,
    y_fundo: float,
    tipo: str = "nenhum",
) -> None:
    """Desenha o divisor vertical entre as duas colunas da página."""
    _validar_campo("divisor_colunas", tipo, DIVISORES_VALIDOS, LAYOUT_PADRAO.divisor_colunas)
    if tipo == "nenhum":
        return

    canvas_obj.setStrokeColor(COR_LINHA_PADRAO)
    if tipo == "linha":
        canvas_obj.setLineWidth(0.5)
        canvas_obj.line(x_centro, y_fundo, x_centro, y_topo)
        return

    # linha_dupla
    canvas_obj.setLineWidth(0.45)
    canvas_obj.line(x_centro - 1.2, y_fundo, x_centro - 1.2, y_topo)
    canvas_obj.line(x_centro + 1.2, y_fundo, x_centro + 1.2, y_topo)


def desenhar_cabecalho_linha(
    canvas_obj: Any,
    x_inicio: float,
    x_fim: float,
    y_linha: float,
    tipo: str = "simples",
) -> None:
    """Desenha a linha horizontal divisória do cabeçalho da primeira página."""
    _validar_campo("cabecalho_linha", tipo, CABECALHOS_VALIDOS, LAYOUT_PADRAO.cabecalho_linha)
    if tipo == "nenhuma":
        return

    if tipo == "simples":
        canvas_obj.setLineWidth(0.6)
        canvas_obj.setStrokeColor(COR_LINHA_PADRAO)
        canvas_obj.line(x_inicio, y_linha, x_fim, y_linha)
        return

    # dupla: linha cinza superior espessa + linha preta inferior fina
    canvas_obj.setLineWidth(1.2)
    canvas_obj.setStrokeColor(COR_LINHA_SUAVE)
    canvas_obj.line(x_inicio, y_linha, x_fim, y_linha)
    canvas_obj.setLineWidth(0.5)
    canvas_obj.setStrokeColor(COR_LINHA_PADRAO)
    canvas_obj.line(x_inicio, y_linha - 2.5, x_fim, y_linha - 2.5)


def desenhar_rodape_pagina(
    canvas_obj: Any,
    pagina_numero: int,
    x_esquerda: float,
    x_direita: float,
    tipo: str = "direita",
    fonte: str = "Helvetica",
    fonte_negrito: str = "Helvetica-Bold",
) -> None:
    """Desenha o número de página no rodapé conforme o estilo configurado."""
    _validar_campo("rodape_pagina", tipo, RODAPES_VALIDOS, LAYOUT_PADRAO.rodape_pagina)
    num_str = str(pagina_numero)

    if tipo == "direita":
        canvas_obj.setFont(fonte, 8.0)
        canvas_obj.setFillColor(COR_RODAPE_PADRAO)
        num_w = _largura_texto(num_str, fonte, 8.0)
        canvas_obj.drawString(x_direita - num_w, 15.0, num_str)
        return

    x_centro = (x_esquerda + x_direita) / 2.0
    if tipo == "centro":
        texto = f"- {num_str} -"
        texto_w = _largura_texto(texto, fonte, 8.0)
        canvas_obj.setFont(fonte, 8.0)
        canvas_obj.setFillColor(COR_RODAPE_PADRAO)
        canvas_obj.drawString(x_centro - (texto_w / 2.0), 15.0, texto)
        return

    # centro_elipse: duas linhas interrompidas ao centro por elipse cinza com número
    y_centro = 18.0
    rx = 11.0
    ry = 6.5
    canvas_obj.setLineWidth(0.5)
    canvas_obj.setStrokeColor(COR_LINHA_SUAVE)
    for dy in (1.2, -1.2):
        canvas_obj.line(x_esquerda, y_centro + dy, x_centro - rx, y_centro + dy)
        canvas_obj.line(x_centro + rx, y_centro + dy, x_direita, y_centro + dy)
    canvas_obj.setFillColor(COR_ELIPSE_FUNDO)
    canvas_obj.ellipse(x_centro - rx, y_centro - ry, x_centro + rx, y_centro + ry, stroke=0, fill=1)
    num_w = _largura_texto(num_str, fonte_negrito, 8.0)
    canvas_obj.setFont(fonte_negrito, 8.0)
    canvas_obj.setFillColor(COR_TEXTO_PADRAO)
    canvas_obj.drawString(x_centro - (num_w / 2.0), y_centro - 2.8, num_str)
