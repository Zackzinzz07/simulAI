"""Sobe as questões autorais da DPDF para a tabela separada `questoes_autorais`.

Uso:
    python -m scripts.importar_autorais [--dry-run]

Elas nunca vão para `questoes`: não têm gabarito de banca e só aparecem em um
simulado quando alguém pede. Rodar de novo atualiza as existentes e não duplica.
"""

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import click

import db
from scrapers.autorais import parser

PASTA = Path(__file__).resolve().parent.parent / "provas_pdf" / "dpdf_treino" / "autorais"
CONCURSO = "dpdf"
CARGO_3 = "Cargo 3: Informática - Banco de Dados"
CARGO_4 = "Cargo 4: Informática - Desenvolvimento de Sistemas"
CARGOS_DO_ARQUIVO = {"d3_": [CARGO_3], "d4_": [CARGO_4], "comum_": [CARGO_3, CARGO_4]}
# A Lei Distrital 4.990/2012 só está no programa de Gestão e Governança do Cargo 3.
SO_CARGO_3 = "4.990"


def cargos_da_questao(nome_arquivo: str, questao: dict) -> list[str]:
    """Cargos em cujo programa a questão cabe, pelo prefixo do arquivo e pelo conteúdo."""
    cargos = next(c for prefixo, c in CARGOS_DO_ARQUIVO.items() if nome_arquivo.startswith(prefixo))
    textos = [questao["enunciado"], questao["comentario"], *questao["alternativas"].values()]
    if len(cargos) > 1 and any(SO_CARGO_3 in texto for texto in textos):
        return [CARGO_3]
    return cargos


@click.command()
@click.option("--dry-run", is_flag=True, help="Conta sem gravar no banco")
def main(dry_run: bool) -> None:
    """Importa os arquivos d3_*, d4_* e comum_* da pasta de autorais."""
    arquivos = sorted(p for p in PASTA.glob("*.txt") if p.name.startswith(tuple(CARGOS_DO_ARQUIVO)))
    por_cargo: Counter = Counter()
    novas = total = 0
    con = db.conectar()
    try:
        for arquivo in arquivos:
            for q in parser.extrair_questoes(arquivo.read_text(encoding="utf-8")):
                q["cargos"] = cargos_da_questao(arquivo.name, q)
                q["concurso"] = CONCURSO
                total += 1
                por_cargo.update(q["cargos"])
                if not dry_run and db.salvar_autoral(con, q):
                    novas += 1
        click.echo(f"Arquivos: {len(arquivos)} | Questões: {total} | Novas: {novas}")
        for cargo, n in sorted(por_cargo.items()):
            click.echo(f"  {cargo}: {n}")
    finally:
        con.close()


if __name__ == "__main__":
    main()
