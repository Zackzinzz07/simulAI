"""Orquestrador de importação de questões de PDFs (Consulplan e Instituto ACCESS).

Atende rigorosamente às diretrizes do CLAUDE.md:
- Gestão de conexão segura via try/finally.
- Módulo de persistência desacoplado de seletores.
- Menos de 850 linhas.
"""

from collections import Counter
import json
from pathlib import Path
import re
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import click

import db
from scrapers.consulplan import parser, texto_base
import taxonomia

BASE_PROVAS = Path(__file__).resolve().parent.parent / "provas_pdf"
ARQUIVO_EXCLUSOES = Path(__file__).resolve().parent / "exclusoes_provas_pdf.txt"


def carregar_exclusoes() -> set[str]:
    """`content_hash` das questões que uma revisão tirou de Informática por não serem de TI."""
    if not ARQUIVO_EXCLUSOES.exists():
        return set()
    linhas = ARQUIVO_EXCLUSOES.read_text(encoding="utf-8").splitlines()
    return {linha.split()[0] for linha in linhas if linha.strip() and not linha.startswith("#")}


def extrair_ano(slug: str) -> int | None:
    """Extrai ano do certame a partir do slug."""
    # Não usa \\b: em "ufac_2025_analista" o _ conta como letra e o ano sumia.
    m = re.search(r"(?<!\d)(20\d\d)(?!\d)", slug)
    return int(m.group(1)) if m else None


def extrair_orgao(slug: str, cab: str) -> str | None:
    """Extrai órgão se estiver claro no slug ou cabeçalho; caso contrário None."""
    cab_upper = (cab or "").upper()
    slug_upper = slug.upper()
    if "BANESTES" in cab_upper or "BANESTES" in slug_upper:
        return "BANESTES"
    if "UFAC" in cab_upper or "UFAC" in slug_upper:
        return "UFAC"
    if "UNIPAMPA" in cab_upper or "UNIPAMPA" in slug_upper:
        return "UNIPAMPA"
    if "CAMARA_BH" in slug_upper or "CÂMARA MUNICIPAL DE BELO HORIZONTE" in cab_upper:
        return "Câmara Municipal de Belo Horizonte"
    if "MPMG" in slug_upper or "MINISTÉRIO PÚBLICO DO ESTADO DE MINAS GERAIS" in cab_upper:
        return "MPMG"
    # MPE-PA
    if "MPE-PA" in slug_upper or "MINISTÉRIO PÚBLICO DO ESTADO DO PARÁ" in cab_upper:
        return "MPE/PA"
    # SAAE Indaiatuba
    if "SAAE" in slug_upper:
        return "SAAE de Indaiatuba"
    # SEFAZ-PI
    if "SEFAZ-PI" in slug_upper:
        return "SEFAZ/PI"
    # TJM-MG
    if "TJM-MG" in slug_upper:
        return "TJM/MG"
    # TJ-MA
    if "TJ-MA" in slug_upper:
        return "TJ/MA"
    # DPE-PR
    if "DPE-PR" in slug_upper:
        return "DPE/PR"
    # TJ-RO
    if "TJ-RO" in slug_upper:
        return "TJ/RO"
    # PRODABEL
    if "PRODABEL" in slug_upper:
        return "PRODABEL"
    # HEMOBRAS
    if "HEMOBRAS" in slug_upper:
        return "HEMOBRÁS"
    return None


def resolver_materia_questao(
    q: dict[str, Any],
    materias_disponiveis: list[str],
) -> tuple[str | None, str | None, str | None, str | None]:
    """Determina (materia, categoria, assunto, tema) para gravação.

    Devolve (None, None, None, None) se a matéria for incerta ou descartada.
    """
    secao = q.get("secao")
    secao_titulo = q.get("secao_titulo")
    en = q["enunciado"]
    alts = q["alternativas"]

    # 1. Seções de matérias básicas expressas no caderno
    if secao == "portugues":
        return "Língua Portuguesa", None, None, None

    if secao in ("logica", "legislacao"):
        if secao_titulo:
            equivalentes = taxonomia.resolver(secao_titulo, materias_disponiveis)
            if len(equivalentes) == 1:
                return equivalentes[0], None, None, None
        return None, None, None, None

    # 2. Seções de TI (específico, informática básica) ou não rotuladas
    topico, score = parser.classificar_cristalina(en, alts)
    if topico is not None:
        slug_tema = parser.TOPICO_SLUGS.get(topico)
        return "Informática", "informatica", topico, slug_tema

    # Seção desconhecida não vira TI por padrão: foi assim que Português, leis e
    # lógica das provas sem título detectado entraram como Informática.
    if secao in ("especifico", "informatica_basica"):
        if parser.FORA_LEI.search(parser.norm_lower(en)):
            return None, None, None, None
        return "Informática", "informatica", "Informática Geral", None

    return None, None, None, None


def listar_alvos(banca_filtro: str) -> list[dict[str, Any]]:
    """Gera lista de alvos de importação com seus arquivos e metadados."""
    alvos: list[dict[str, Any]] = []

    # Consulplan
    if banca_filtro in ("todas", "consulplan"):
        pasta_qc = BASE_PROVAS / "consulplan" / "qc"
        if pasta_qc.exists():
            for p in sorted(pasta_qc.iterdir()):
                if p.is_dir() and (p / "prova.pdf").exists():
                    alvos.append({
                        "banca": "INSTITUTO CONSULPLAN",
                        "pasta": p,
                        "arquivo_prova": "prova.pdf",
                        "slug": p.name,
                    })
        # Avulsas Consulplan
        for avulsa in ("camara_bh_2024_analista_ti_desenvolvimento", "mpmg_2023_analista_ti_infraestrutura"):
            p = BASE_PROVAS / "consulplan" / avulsa
            if p.exists() and (p / "prova.pdf").exists():
                alvos.append({
                    "banca": "INSTITUTO CONSULPLAN",
                    "pasta": p,
                    "arquivo_prova": "prova.pdf",
                    "slug": avulsa,
                })

    # Instituto ACCESS
    if banca_filtro in ("todas", "access"):
        pasta_access = BASE_PROVAS / "instituto_access"
        # Banestes (3 cadernos)
        p_banestes = pasta_access / "banestes_2024_analista_ti"
        if p_banestes.exists():
            for cad in ("desenvolvimento_sistemas.pdf", "seguranca_informacao.pdf", "suporte_infraestrutura.pdf"):
                if (p_banestes / cad).exists():
                    alvos.append({
                        "banca": "Instituto ACCESS",
                        "pasta": p_banestes,
                        "arquivo_prova": cad,
                        "slug": f"banestes_2024_{Path(cad).stem}",
                    })
        # UFAC
        p_ufac = pasta_access / "ufac_2025_analista_ti"
        if p_ufac.exists() and (p_ufac / "prova.pdf").exists():
            alvos.append({
                "banca": "Instituto ACCESS",
                "pasta": p_ufac,
                "arquivo_prova": "prova.pdf",
                "slug": "ufac_2025_analista_ti",
            })
        # UNIPAMPA
        p_unipampa = pasta_access / "unipampa_2026_analista_ti"
        if p_unipampa.exists() and (p_unipampa / "prova.pdf").exists():
            alvos.append({
                "banca": "Instituto ACCESS",
                "pasta": p_unipampa,
                "arquivo_prova": "prova.pdf",
                "slug": "unipampa_2026_analista_ti",
            })

    return alvos


def processar_alvo(
    con,
    alvo: dict[str, Any],
    materias_disponiveis: list[str],
    dry_run: bool,
    stats: Counter,
    stats_materias: Counter,
    bloqueadas_enunciado: list[dict[str, Any]],
    exclusoes: set[str],
) -> dict[str, Any]:
    """Processa um alvo de caderno e gabarito, auditando ou gravando."""
    pasta = alvo["pasta"]
    arq = alvo["arquivo_prova"]
    slug = alvo["slug"]
    banca = alvo["banca"]

    qs, info = parser.processar(pasta, arquivo_prova=arq)
    status_parser = info.get("status")
    stats[f"status_{status_parser}"] += 1

    if status_parser != "ok":
        return {"slug": slug, "status": status_parser, "extraidas": len(qs), "info": info}

    cab = info.get("cab", "")
    cargo = info.get("cargo_gab") or info.get("cargo_prova") or "Analista de TI"
    ano = extrair_ano(slug)
    orgao = extrair_orgao(slug, cab)

    contagem_alvo = Counter()
    textos = texto_base.atribuir(texto_base.texto_inicial(Path(pasta) / arq), qs)

    for q in qs:
        stats["total_extraidas"] += 1
        contagem_alvo["extraidas"] += 1

        en = parser.limpo(q["enunciado"])
        alts = {k: parser.limpo(v) for k, v in q["alternativas"].items()}
        gab = q.get("gabarito")

        # 1. Filtro de gabarito
        if not gab or gab not in alts:
            stats["descarte_sem_gabarito_ou_anulada"] += 1
            contagem_alvo["sem_gabarito"] += 1
            continue

        # 2. Filtro de imagem ou contexto externo ausente
        texto_q = textos.get(q["numero"])
        if q.get("imagem") or (q.get("depende_contexto") and not texto_q):
            stats["descarte_imagem_ou_contexto"] += 1
            contagem_alvo["imagem_contexto"] += 1
            continue

        # 2b. Questão de Português (ou que cite parágrafo) sem o texto a que se refere
        secao_port = q.get("secao") == "portugues"
        depende = texto_base.cita_texto(en, alts) if secao_port else texto_base.cita_paragrafo(en, alts)
        if depende and not texto_q:
            stats["descarte_sem_texto_base"] += 1
            contagem_alvo["sem_texto_base"] += 1
            continue

        # 3. Filtro de incompletude (anexo/tabela não capturados)
        if not texto_q and parser.incompleta(en):
            stats["descarte_incompleta"] += 1
            contagem_alvo["incompleta"] += 1
            continue

        # 4. Filtro de contaminação (cabeçalho/rodapé vazando)
        if parser.contaminada(en, alts):
            stats["descarte_contaminada"] += 1
            contagem_alvo["contaminada"] += 1
            continue

        # 5. Resolução da matéria
        materia, categoria, assunto, tema = resolver_materia_questao(q, materias_disponiveis)
        if not materia:
            stats["descarte_materia_incerta_ou_fora"] += 1
            contagem_alvo["materia_incerta"] += 1
            continue

        # Monta questão formatada
        id_qc = f"pdf_{slug}_{q['numero']}"
        questao_dict = {
            "id_qc": id_qc,
            "enunciado": en,
            "alternativas": alts,
            "gabarito": gab,
            "materia": materia,
            "categoria": categoria,
            "assunto": assunto,
            "tema": tema,
            "ano": ano,
            "banca": banca,
            "orgao": orgao,
            "cargo": cargo,
            "prova": slug,
            "fonte": "prova_pdf",
            "formato": "multipla_escolha",
            "imagens": [],
            "imagens_urls": [],
            "texto_associado": texto_q,
        }

        # Verificação de deduplicação
        c_hash = db.content_hash(en, alts)
        h_enunc = db.hash_enunciado(en)

        if c_hash in exclusoes:
            stats["descarte_revisao_nao_ti"] += 1
            contagem_alvo["revisao_nao_ti"] += 1
            continue

        # Checa se já existe por content_hash
        row_content = con.execute(
            "SELECT id FROM questoes WHERE content_hash = %s", (c_hash,)
        ).fetchone()
        if row_content:
            # A mesma questão pode já existir sem o texto (ex.: vinda do PCI).
            if texto_q and not dry_run:
                con.execute(
                    "UPDATE questoes SET texto_associado=%s WHERE id=%s"
                    " AND COALESCE(texto_associado, '') = ''",
                    (texto_q, row_content["id"]),
                )
                con.commit()
            stats["duplicada_real_content_hash"] += 1
            contagem_alvo["duplicada_conteudo"] += 1
            continue

        # Checa colisão de hash de enunciado curto com conteúdo diferente
        row_enunc = con.execute(
            "SELECT id, enunciado FROM questoes WHERE hash_enunciado = %s", (h_enunc,)
        ).fetchone()
        if row_enunc:
            stats["bloqueada_hash_enunciado_curto"] += 1
            contagem_alvo["bloqueada_hash_enunciado"] += 1
            bloqueadas_enunciado.append({
                "slug": slug,
                "numero": q["numero"],
                "enunciado": en[:120],
                "existente_id": row_enunc["id"],
                "existente_enunciado": row_enunc["enunciado"][:120],
            })
            continue

        # Questão aceita para inserção
        stats["aprovadas"] += 1
        stats_materias[f"{banca} - {materia}"] += 1
        contagem_alvo["aceitas"] += 1

        if not dry_run:
            salvou = db.salvar_questao(con, questao_dict)
            if salvou:
                stats["inseridas_efetivas"] += 1
            else:
                stats["falha_ao_salvar"] += 1

    return {
        "slug": slug,
        "status": "ok",
        "cargo": cargo,
        "contagem": dict(contagem_alvo),
    }


@click.command()
@click.option("--dry-run", is_flag=True, default=False, help="Executa auditoria sem gravar no banco")
@click.option("--banca", type=click.Choice(["todas", "consulplan", "access"]), default="todas", help="Bancas alvo")
def main(dry_run: bool, banca: str):
    """Importador de questões em PDF com tratamento estrito de integridade."""
    modo = "DRY-RUN (SIMULAÇÃO)" if dry_run else "IMPORTAÇÃO EFETIVA"
    click.echo(f"=== INICIANDO {modo} | BANCA: {banca.upper()} ===")

    alvos = listar_alvos(banca)
    click.echo(f"Total de provas/cadernos encontrados: {len(alvos)}")

    con = db.conectar()
    stats: Counter = Counter()
    stats_materias: Counter = Counter()
    bloqueadas_enunciado: list[dict[str, Any]] = []
    exclusoes = carregar_exclusoes()

    try:
        materias_disponiveis = [
            r["nome"] for r in con.execute("SELECT nome FROM materias").fetchall()
        ]
        click.echo(f"Matérias disponíveis no banco para taxonomia: {len(materias_disponiveis)}")

        resumos = []
        for i, alvo in enumerate(alvos, 1):
            res = processar_alvo(
                con,
                alvo,
                materias_disponiveis,
                dry_run,
                stats,
                stats_materias,
                bloqueadas_enunciado,
                exclusoes,
            )
            resumos.append(res)
            slug = alvo["slug"]
            if res.get("status") == "ok":
                cnt = res.get("contagem", {})
                click.echo(
                    f"[{i:03d}/{len(alvos):03d}] {slug[:65]:<65} | "
                    f"Ext: {cnt.get('extraidas', 0):2d} | "
                    f"Ok: {cnt.get('aceitas', 0):2d} | "
                    f"Dup: {cnt.get('duplicada_conteudo', 0):2d} | "
                    f"Desc: {cnt.get('sem_gabarito', 0) + cnt.get('imagem_contexto', 0) + cnt.get('incompleta', 0) + cnt.get('contaminada', 0) + cnt.get('materia_incerta', 0):2d}"
                )
            else:
                click.echo(
                    f"[{i:03d}/{len(alvos):03d}] {slug[:65]:<65} | STATUS: {res.get('status')}"
                )

        # Balanço Geral
        click.echo("\n==================== BALANÇO GERAL ====================")
        click.echo(f"Provas/cadernos analisados: {len(alvos)}")
        click.echo(f"Total de questões extraídas dos PDFs: {stats['total_extraidas']}")
        click.echo(f"Questões aprovadas: {stats['aprovadas']}")
        if not dry_run:
            click.echo(f"Questões efetivamente inseridas no banco: {stats['inseridas_efetivas']}")
            click.echo(f"Falhas inesperadas na persistência: {stats['falha_ao_salvar']}")

        click.echo("\n--- DESCARTE POR MOTIVO ---")
        click.echo(f"  Sem gabarito ou anuladas: {stats['descarte_sem_gabarito_ou_anulada']}")
        click.echo(f"  Imagem ou contexto ausente: {stats['descarte_imagem_ou_contexto']}")
        click.echo(f"  Sem o texto-base a que se referem: {stats['descarte_sem_texto_base']}")
        click.echo(f"  Fora de TI, por revisão manual: {stats['descarte_revisao_nao_ti']}")
        click.echo(f"  Incompletas (anexo ausente no texto): {stats['descarte_incompleta']}")
        click.echo(f"  Contaminadas (cabeçalho/rodapé vazado): {stats['descarte_contaminada']}")
        click.echo(f"  Matéria incerta ou fora do escopo: {stats['descarte_materia_incerta_ou_fora']}")

        click.echo("\n--- DUPLICATAS E COLISÕES DE HASH ---")
        click.echo(f"  Duplicatas reais de conteúdo (content_hash): {stats['duplicada_real_content_hash']}")
        click.echo(f"  Bloqueadas por hash de enunciado curto (hash_enunciado): {stats['bloqueada_hash_enunciado_curto']}")

        click.echo("\n--- DISTRIBUIÇÃO POR BANCA E MATÉRIA (APROVADAS) ---")
        for k, v in sorted(stats_materias.items()):
            click.echo(f"  {k}: {v}")

        if bloqueadas_enunciado:
            click.echo(f"\n--- AMOSTRA DE BLOQUEADAS POR ENUNCIADO CURTO ({len(bloqueadas_enunciado)}) ---")
            for b in bloqueadas_enunciado[:5]:
                click.echo(f"  [{b['slug']} Q{b['numero']}] '{b['enunciado']}' (id_existente: {b['existente_id']})")

    finally:
        con.close()
        click.echo("Conexão com PostgreSQL fechada com segurança.")


if __name__ == "__main__":
    main()
