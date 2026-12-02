"""Orquestrador CLI para medir e gravar perfis de cobrança de bancas.

Uso:
    python -m scripts.medir_perfil_banca <slug> [<slug>...]
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path
from typing import Any

import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import db  # noqa: E402
from scripts.perfil_banca import (  # noqa: E402
    NOMES_OFICIAIS_BANCA,
    medir_perfil,
    montar_documento_perfil,
    normalizar_slug_banca,
    variantes_banca,
)

MIN_QUESTOES = 200
SAIDA_DIR = ROOT_DIR / "configuracoes_bancas" / "cobranca"

_SQL_QUESTOES_BANCA = (
    "SELECT DISTINCT ON (COALESCE(content_hash, id::text))"
    " materia, enunciado, alternativas, texto_associado, fonte, ano, formato"
    " FROM questoes"
    " WHERE LOWER(TRIM(banca)) = ANY(%s)"
    " ORDER BY COALESCE(content_hash, id::text), id"
)


def buscar_questoes_banca(con: Any, slug: str) -> list[dict[str, Any]]:
    """Busca questões deduplicadas de todas as variantes conhecidas da banca."""
    variantes = variantes_banca(slug)
    linhas = con.execute(_SQL_QUESTOES_BANCA, (variantes,)).fetchall()
    return [dict(linha) for linha in linhas]


def gerar_cabecalho_yaml(slug: str, total_questoes: int, hoje: date | None = None) -> str:
    """Monta cabeçalho em comentário explicando método, data, fonte e ressalva."""
    data_str = (hoje or date.today()).strftime("%d/%m/%Y")
    nome = NOMES_OFICIAIS_BANCA.get(slug, slug.upper())
    return (
        f"# Perfil de cobrança — {nome}\n"
        f"#\n"
        f"# Como foi medido: automático via scripts/medir_perfil_banca.py"
        f" ({total_questoes} questões).\n"
        f"# Data da medição: {data_str}\n"
        f"# Fonte: acervo local (questões não distribuídas; apenas medidas agregadas).\n"
        f"# Aviso: questões de agregadores podem conter erro de gabarito, mas isso não\n"
        f"# afeta as medidas de formato, extensão e estilo de enunciado.\n"
    )


def gravar_perfil_yaml(slug: str, documento: dict[str, Any], total_questoes: int) -> Path:
    """Grava o YAML do perfil em configuracoes_bancas/cobranca/<slug>.yaml."""
    SAIDA_DIR.mkdir(parents=True, exist_ok=True)
    destino = SAIDA_DIR / f"{slug}.yaml"
    cabecalho = gerar_cabecalho_yaml(slug, total_questoes)
    corpo = yaml.safe_dump(
        documento,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
    )
    destino.write_text(cabecalho + corpo, encoding="utf-8")
    return destino


def processar_banca(con: Any, slug_entrada: str) -> bool:
    """Mede e grava o perfil de uma banca; retorna True se gravou o YAML."""
    slug = normalizar_slug_banca(slug_entrada)
    if slug is None:
        print(f"Aviso: banca '{slug_entrada}' não reconhecida nos aliases; ignorada.")
        return False

    questoes = buscar_questoes_banca(con, slug)
    if len(questoes) < MIN_QUESTOES:
        print(
            f"Aviso: '{slug}' tem {len(questoes)} questões (mínimo {MIN_QUESTOES});"
            " perfil não gravado."
        )
        return False

    medidas = medir_perfil(questoes)
    documento = montar_documento_perfil(slug, questoes, medidas)
    destino = gravar_perfil_yaml(slug, documento, len(questoes))
    print(f"OK: '{slug}' ({len(questoes)} questões) -> {destino}")
    return True


def main(argv: list[str] | None = None) -> int:
    """Ponto de entrada CLI."""
    parser = argparse.ArgumentParser(
        description="Mede o perfil de cobrança por banca no acervo local e grava YAML."
    )
    parser.add_argument("bancas", nargs="+", help="Slugs das bancas (ex.: cebraspe fgv)")
    args = parser.parse_args(argv)

    con = db.conectar()
    try:
        for slug_entrada in args.bancas:
            processar_banca(con, slug_entrada)
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
