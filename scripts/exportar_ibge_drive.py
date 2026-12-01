"""Monta a pasta de estudo do IBGE Recenseador para subir no Drive.

Uso:
    python -m scripts.exportar_ibge_drive [pasta_de_saida] [--simulados N]

Estrutura gerada:
    01 - Língua Portuguesa/01 - I - Compreensão de texto/Questões.pdf  (uma pasta por conteúdo)
    Simulados/Simulado 01.pdf ...  (60 questões no quadro do edital, sem repetir entre si)
    Provas anteriores do IBGE/  (cadernos e gabaritos oficiais usados no banco)
    Apostila/  (apostila oficial de Conhecimentos Técnicos)
    TODAS AS QUESTÕES.pdf

As questões vêm do mesmo `montar_prova` do exportador geral, então valem os vínculos
de `questoes_edital` e os ajustes da auditoria.
"""

import random
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import click

import db
from scripts.exportar_questoes_edital import (
    OUTROS,
    PROVAS,
    RAIZ,
    escrever_pdf,
    juntar_formatos,
    montar_prova,
)
from simulados.gerador_multibanca import GeradorSimuladoMultiBanca

TREINO = RAIZ / "provas_pdf" / "ibge_treino"
SAIDA_PADRAO = TREINO / "drive"
PROVA = next(p for p in PROVAS if p["concurso"] == "ibge")
# Quadro do item 10.6 do Edital n.º 03/2026, na ordem da prova.
QUADRO = {"Língua Portuguesa": 15, "Matemática": 15, "Conhecimentos Técnicos": 30}
# Nome do arquivo em `originais/` -> nome na pasta de provas anteriores.
PROVAS_ANTERIORES = {
    "fgv2021_recenseador": "FGV 2021 - Recenseador",
    "fgv2021_acm_acs": "FGV 2021 - Agente Censitário Municipal e Supervisor",
    "ibfc2026_acr": "IBFC 2026 - Agente Censitário Regional (Censo Agro)",
    "ibfc2026_acs": "IBFC 2026 - Agente Censitário Supervisor (Censo Agro)",
    "avalia2026_acq": "Avalia 2026 - Agente Censitário de Qualidade (Censo Agro)",
    "fgv2026_apm": "FGV 2026 - Agente de Pesquisas e Mapeamento",
    "fgv2026_scq": "FGV 2026 - Supervisor de Coleta e Qualidade",
    "cesgranrio2006_recenseador": "Cesgranrio 2006 - Recenseador (Censo Agro)",
    "cesgranrio2006_acm_acs": "Cesgranrio 2006 - ACM e ACS (Censo Agro)",
    "cesgranrio2009_recenseador": "Cesgranrio 2009 - Recenseador",
    "cesgranrio2009_acm_acs": "Cesgranrio 2009 - Agente Censitário Municipal e Supervisor",
    "cesgranrio2010_recenseador": "Cesgranrio 2010 - Recenseador",
    "fgv2017_recenseador": "FGV 2017 - Recenseador (Censo Agro)",
    "fgv2017_acm_acs": "FGV 2017 - ACM e ACS (Censo Agro)",
    "ibade2019_recenseador": "IBADE 2019 - Recenseador",
    "ibade2019_acm_acs": "IBADE 2019 - Agente Censitário Municipal e Supervisor",
    "ibade2020_recenseador": "IBADE 2020 - Recenseador (teste de homologação)",
}
GABARITOS = {"fgv2026_apm": "fgv_apm_scq_gab.pdf"}


def nome_seguro(texto: str, limite: int = 90) -> str:
    """Nome de arquivo sem caractere proibido, cortado em palavra inteira."""
    limpo = re.sub(r'[\\/:*?"<>|]', "", texto).strip().rstrip(".")
    if len(limpo) <= limite:
        return limpo
    return limpo[:limite].rsplit(" ", 1)[0].rstrip(".,;")


def escrever_conteudos(saida: Path, grupo: dict, ordem: dict[str, list[str]]) -> list[str]:
    """Uma pasta por matéria e por conteúdo; devolve os conteúdos que ficaram sem questão."""
    sem_questao = []
    for m, (materia, itens) in enumerate(ordem.items(), 1):
        topicos = grupo.get(materia) or {}
        for t, topico in enumerate([*itens, OUTROS], 1):
            questoes = topicos.get(topico)
            if not questoes:
                if topico != OUTROS:
                    sem_questao.append(f"{materia}: {topico}")
                continue
            pasta = saida / f"{m:02d} - {materia}" / nome_seguro(f"{t:02d} - {topico}")
            pasta.mkdir(parents=True, exist_ok=True)
            titulo = f"{PROVA['titulo']} | {materia} | {topico}"
            escrever_pdf(
                pasta / "Questões.pdf",
                {**PROVA, "titulo": titulo},
                {materia: {topico: questoes}},
                {materia: itens},
                0,
            )
    return sem_questao


def sortear_simulados(grupo: dict, ordem: dict[str, list[str]], quantos: int) -> list[list[dict]]:
    """Simulados no quadro do edital, sem repetir questão, alternando os conteúdos."""
    sorteio = random.Random(31012027)
    filas = {
        materia: {t: sorteio.sample(qs, len(qs)) for t, qs in (grupo.get(materia) or {}).items()}
        for materia in QUADRO
    }
    simulados = []
    for _ in range(quantos):
        simulado = []
        for materia, quantidade in QUADRO.items():
            topicos = [t for t in [*ordem[materia], OUTROS] if filas[materia].get(t)]
            sorteio.shuffle(topicos)
            escolhidas: list[dict] = []
            while len(escolhidas) < quantidade and topicos:
                for topico in list(topicos):
                    if len(escolhidas) == quantidade:
                        break
                    if filas[materia][topico]:
                        escolhidas.append(filas[materia][topico].pop())
                    else:
                        topicos.remove(topico)
            if len(escolhidas) < quantidade:
                return simulados
            simulado += [{**q, "materia": materia} for q in escolhidas]
        simulados.append(simulado)
    return simulados


def copiar_provas(saida: Path) -> int:
    origem = TREINO / "originais"
    destino = saida / "Provas anteriores do IBGE"
    destino.mkdir(parents=True, exist_ok=True)
    copiados = 0
    for slug, nome in PROVAS_ANTERIORES.items():
        for arquivo, sufixo in (
            (f"{slug}.pdf", ""),
            (GABARITOS.get(slug, f"{slug}_gab.pdf"), " - gabarito"),
        ):
            if (origem / arquivo).exists():
                shutil.copy2(origem / arquivo, destino / f"{nome}{sufixo}.pdf")
                copiados += 1
            elif sufixo and (TREINO / "texto" / f"{slug}_gab.txt").exists():
                # A Avalia publica o gabarito só na página, sem PDF.
                shutil.copy2(TREINO / "texto" / f"{slug}_gab.txt", destino / f"{nome}{sufixo}.txt")
                copiados += 1
    apostila = saida / "Apostila"
    apostila.mkdir(exist_ok=True)
    shutil.copy2(
        TREINO / "apostila_conhecimentos_tecnicos.pdf",
        apostila / "Apostila oficial - Conhecimentos Técnicos do 12º Censo Agro.pdf",
    )
    return copiados


@click.command()
@click.argument("saida", type=click.Path(path_type=Path), default=SAIDA_PADRAO)
@click.option("--simulados", "quantos", type=int, default=3, help="Quantos simulados de 60")
def main(saida: Path, quantos: int) -> None:
    """Gera a pasta de estudo do IBGE Recenseador."""
    if saida.exists():
        shutil.rmtree(saida)
    saida.mkdir(parents=True)
    con = db.conectar()
    try:
        grupos, ordem, balanco = montar_prova(con, PROVA)
        # Só entra o que cabe num item do edital: "Outros assuntos" fica fora do material.
        unido = juntar_formatos(grupos)
        grupo = {m: {t: qs for t, qs in ts.items() if t != OUTROS} for m, ts in unido.items()}
        fora = sum(len(ts.get(OUTROS, [])) for ts in unido.values())
        click.echo(f"Questões: {dict(balanco)} | fora do edital, não exportadas: {fora}")
        sem_questao = escrever_conteudos(saida, grupo, ordem)
        escrever_pdf(saida / "TODAS AS QUESTÕES.pdf", PROVA, grupo, ordem, 0)
        pasta_simulados = saida / "Simulados"
        pasta_simulados.mkdir()
        gerador = GeradorSimuladoMultiBanca(
            "multipla_escolha",
            con=con,
            concurso="ibge",
            cargo="Recenseador",
            concurso_nome="PSS 03/2026 - 12º Censo Agropecuário, Florestal e Aquícola",
        )
        simulados = sortear_simulados(grupo, ordem, quantos)
        for n, questoes in enumerate(simulados, 1):
            gerador.gerar(len(questoes), str(pasta_simulados / f"Simulado {n:02d}.pdf"), questoes)
    finally:
        con.close()
    copiados = copiar_provas(saida)
    click.echo(f"Simulados: {len(simulados)} de {quantos} pedidos | provas copiadas: {copiados}")
    for item in sem_questao:
        click.echo(f"  [SEM QUESTÃO] {item}")


if __name__ == "__main__":
    main()
