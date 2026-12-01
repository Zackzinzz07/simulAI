"""Monta um simulado com a FORMA de um edital, usando questões de qualquer banca.

É o modo treino: mesmo número de questões e mesma proporção de matérias que a
prova real cobra, mas o conteúdo vem do acervo inteiro — prefeituras, conselhos,
outras bancas. Serve para treinar a distribuição da prova antes de ela existir,
e é diferente do modo "prova real", que reproduz um caderno oficial item a item.

Três coisas que este módulo NÃO faz, e cada uma tem cicatriz:

  Não completa com questão de outra matéria. O gerador antigo tinha um
  "backfill genérico" que, ao não achar nada para uma matéria, puxava questão
  de qualquer lugar — foi assim que um simulado do PMDF saiu com Lei Municipal
  de Estância/SE debaixo de "Legislação Específica da PMDF e RIDE".

  Não inventa correspondência de nome. Quem traduz é `taxonomia`, que erra para
  excluir: na dúvida devolve vazio, e o guardrail impede que Direito Penal
  Militar vire Direito Penal.

  Não esconde o buraco. Devolve em `lacunas` o que faltou, matéria por matéria,
  para quem chamou avisar em vez de entregar um simulado torto em silêncio.
"""

from dataclasses import dataclass, field
from typing import Any

import db
import edital_loader
import taxonomia


@dataclass
class Simulado:
    """O que foi montado, e o que não deu para montar."""

    questoes: list[dict[str, Any]] = field(default_factory=list)
    lacunas: dict[str, int] = field(default_factory=dict)
    buracos_edital: dict[str, list[str]] = field(default_factory=dict)

    @property
    def completo(self) -> bool:
        return not self.lacunas



def _dividir(quantidade: int, partes: int) -> list[int]:
    """Reparte uma cota entre N matérias, sobrando o resto para as primeiras."""
    base, resto = divmod(quantidade, partes)
    return [base + (1 if i < resto else 0) for i in range(partes)]


_FORMATOS_CANONICOS = {"certo_errado", "multipla_escolha"}


def _normalizar_formato(formato: str | None) -> str | None:
    """ "Certo_Errado"/"Multipla_Escolha" (como o YAML do edital grava) vira o
    valor canônico do banco (ver migrations/migration_003.py). Sem
    correspondência, devolve None — filtrar por lixo esvaziaria o sorteio
    inteiro em silêncio, o que é pior que não filtrar."""
    if not formato:
        return None
    chave = formato.strip().lower().replace("-", "_")
    return chave if chave in _FORMATOS_CANONICOS else None


def _obter_info_mapeamento(
    mapeamento: dict[str, Any] | None, materia_do_edital: str
) -> tuple[list[str], list[str]]:
    """Devolve (categorias_banco, buracos_edital) para a matéria segundo o mapeamento."""
    if not mapeamento or "materias" not in mapeamento:
        return [], []

    materias_map = mapeamento["materias"]
    info = materias_map.get(materia_do_edital)
    if not info:
        norm_edital = taxonomia.normalizar(materia_do_edital)
        for k, v in materias_map.items():
            if taxonomia.normalizar(k) == norm_edital:
                info = v
                break

    if not info or "topicos" not in info:
        return [], []

    categorias: list[str] = []
    buracos: list[str] = []
    for t in info["topicos"]:
        cats = t.get("categorias_banco") or []
        status = t.get("status", "")
        if cats and "MATCH" in status:
            categorias.extend(cats)
        else:
            buracos.append(t.get("topico_edital", ""))

    return list(dict.fromkeys(categorias)), buracos


def _buscar_conteudo_ids(con, categorias: list[str], materia_nome: str) -> list[int]:
    """Busca IDs de conteudos correspondentes às categorias para a matéria informada."""
    if not categorias:
        return []
    cur = con.execute(
        "SELECT c.id, m.nome as materia FROM conteudos c"
        " JOIN materias m ON c.materia_id = m.id"
        " WHERE c.nome = ANY(%s)",
        (categorias,),
    )
    norm_alvo = taxonomia.normalizar(materia_nome)
    return [
        r["id"]
        for r in cur.fetchall()
        if r["materia"] == materia_nome or taxonomia.normalizar(r["materia"]) == norm_alvo
    ]


def montar(
    con,
    pesos: dict[str, int],
    quantidade: int | None = None,
    formato: str | None = None,
    banca: str | None = None,
    concurso: str | None = None,
    cargo: str | None = None,
    incluir_autorais: bool = False,
    selecao: dict[str, dict[str, Any]] | None = None,
    opcoes: int | None = None,
    concurso_vinculos: str | None = None,
) -> Simulado:
    """Monta o simulado a partir do quadro de matérias do edital.

    `pesos` é `{nome no edital: quantas questões}` — o que sai direto do YAML em
    `configuracoes_editais/`. A conexão vem aberta (CLAUDE.md 2). A ordem das
    matérias no simulado final é a ordem de `pesos` (a do edital).

    `quantidade` existe só para simulados menores que a prova inteira; a
    proporção entre matérias é preservada.

    `formato`/`banca`: filtros repassados a `db.sortear_questoes`.
    `concurso`/`cargo`: parâmetros opcionais para carregar mapeamento oficial
    de tópicos do edital e estratificar o sorteio por conteúdo.
    `incluir_autorais`: questões autorais do cargo completam o que faltar de
    questão real. Sem esse pedido, nunca entram.
    `selecao`: `{nome no edital: {materias, temas, fonte, orgao, sem_acervo}}`,
    para quando o nome da matéria não basta (ver `edital_loader.obter_selecao`).
    Os filtros valem também na segunda busca, sem banca. `sem_acervo` declara que
    o banco não tem o que o edital pede: sai como lacuna, sem procurar parecido.
    `opcoes`: número exato de alternativas exigido pelo edital.
    `concurso_vinculos`: slug do edital em `questoes_edital`. A matéria que tem
    questões ligadas a ela usa só essas; assim "DevOps" não recebe outro assunto de
    Informática, e o que faltar sai como lacuna.
    """
    formato = _normalizar_formato(formato)
    total_edital = sum(pesos.values()) or 1
    escala = (quantidade / total_edital) if quantidade else 1.0

    mapeamento = None
    if concurso:
        mapeamento = edital_loader.carregar_mapeamento(concurso, cargo)

    disponiveis = [
        linha["materia"]
        for linha in con.execute("SELECT DISTINCT materia FROM questoes").fetchall()
        if linha["materia"]
    ]

    if incluir_autorais:
        disponiveis = list(dict.fromkeys(disponiveis + db.materias_autorais(con, cargo)))
    selecao = selecao or {}
    com_vinculo = set()
    if concurso_vinculos:
        com_vinculo = db.materias_vinculadas(con, concurso_vinculos, cargo)

    simulado = Simulado()
    vistos: set[int] = set()

    for materia_do_edital, peso in pesos.items():
        alvo = round(peso * escala)
        if alvo <= 0:
            continue

        cats_edital, buracos = _obter_info_mapeamento(mapeamento, materia_do_edital)
        if buracos:
            simulado.buracos_edital[materia_do_edital] = buracos

        if materia_do_edital in com_vinculo:
            # Pede a mais porque a mesma questão pode já ter saído em outra matéria.
            sorteadas = db.sortear_vinculadas(
                con,
                concurso_vinculos,
                cargo,
                materia_do_edital,
                alvo + len(vistos),
                banca=banca,
                opcoes=opcoes,
            )
            colhidas = [q for q in sorteadas if q["id"] not in vistos][:alvo]
            if incluir_autorais and len(colhidas) < alvo:
                colhidas += db.sortear_autorais(con, materia_do_edital, alvo - len(colhidas), cargo)
            vistos.update(q["id"] for q in colhidas)
            colhidas = taxonomia.agrupar_por_texto_associado(colhidas)
            simulado.questoes.extend(colhidas)
            if len(colhidas) < alvo:
                simulado.lacunas[materia_do_edital] = alvo - len(colhidas)
            continue

        filtros = selecao.get(materia_do_edital) or {}
        if filtros.get("sem_acervo"):
            simulado.lacunas[materia_do_edital] = alvo
            continue
        equivalentes = filtros.get("materias") or taxonomia.resolver(
            materia_do_edital, disponiveis
        )
        if not equivalentes:
            simulado.lacunas[materia_do_edital] = alvo
            continue

        colhidas: list[dict[str, Any]] = []
        for nome, cota in zip(equivalentes, _dividir(alvo, len(equivalentes))):
            conteudo_ids = _buscar_conteudo_ids(con, cats_edital, nome) if cats_edital else None
            sorteadas = db.sortear_questoes(
                con,
                nome,
                cota,
                banca=banca,
                formato=formato,
                conteudo_ids=conteudo_ids,
                estratificado=True,
                temas=filtros.get("temas"),
                fonte=filtros.get("fonte"),
                orgao=filtros.get("orgao"),
                opcoes=opcoes,
            )
            if len(sorteadas) < cota and banca:
                extras = db.sortear_questoes(
                    con,
                    nome,
                    cota - len(sorteadas),
                    formato=formato,
                    conteudo_ids=conteudo_ids,
                    estratificado=True,
                    temas=filtros.get("temas"),
                    fonte=filtros.get("fonte"),
                    orgao=filtros.get("orgao"),
                    opcoes=opcoes,
                )
                sorteadas.extend(extras)
            if incluir_autorais and len(sorteadas) < cota:
                sorteadas.extend(db.sortear_autorais(con, nome, cota - len(sorteadas), cargo))
            for questao in sorteadas:
                if questao["id"] not in vistos:
                    vistos.add(questao["id"])
                    colhidas.append(questao)

        colhidas = taxonomia.ordenar_questoes(colhidas, materia_do_edital)
        colhidas = taxonomia.agrupar_por_texto_associado(colhidas)

        simulado.questoes.extend(colhidas)
        if len(colhidas) < alvo:
            simulado.lacunas[materia_do_edital] = alvo - len(colhidas)

    return simulado


def disponibilidade(
    con,
    pesos: dict[str, int],
    cargo: str | None = None,
    formato: str | None = None,
    selecao: dict[str, dict[str, Any]] | None = None,
    opcoes: int | None = None,
    concurso_vinculos: str | None = None,
) -> dict[str, dict[str, int]]:
    """Por matéria do edital: questões reais, quantas têm gabarito e quantas autorais.

    Decide a origem de cada matéria como `montar` decide, para o aviso que o site
    mostra antes de gerar bater com o que o simulado de fato vai trazer.
    """
    formato = _normalizar_formato(formato)
    selecao = selecao or {}
    com_vinculo: set[str] = set()
    if concurso_vinculos:
        com_vinculo = db.materias_vinculadas(con, concurso_vinculos, cargo)
    nomes_no_banco = [
        linha["materia"]
        for linha in con.execute("SELECT DISTINCT materia FROM questoes").fetchall()
        if linha["materia"]
    ]

    resultado: dict[str, dict[str, int]] = {}
    for materia in pesos:
        filtros = selecao.get(materia) or {}
        reais = {"total": 0, "com_gabarito": 0}
        if materia in com_vinculo:
            reais = db.contar_vinculadas(con, concurso_vinculos, cargo, materia)
        elif not filtros.get("sem_acervo"):
            nomes = filtros.get("materias") or taxonomia.resolver(materia, nomes_no_banco)
            for nome in nomes:
                parte = db.contar_questoes(
                    con,
                    nome,
                    temas=filtros.get("temas"),
                    fonte=filtros.get("fonte"),
                    orgao=filtros.get("orgao"),
                    formato=formato,
                    opcoes=opcoes,
                )
                reais["total"] += parte["total"]
                reais["com_gabarito"] += parte["com_gabarito"]
        autorais = 0 if filtros.get("sem_acervo") else db.contar_autorais(con, materia, cargo)
        resultado[materia] = {
            "reais": reais["total"],
            "com_gabarito": reais["com_gabarito"],
            "autorais": autorais,
        }
    return resultado
