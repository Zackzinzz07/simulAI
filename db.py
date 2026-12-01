"""Banco PostgreSQL de questões: conexão, criação de tabelas, salvar com dedupe."""

import hashlib
import json
import re

import psycopg2
import psycopg2.errors
from psycopg2.extras import RealDictCursor

import sanitizacao

try:
    from . import config
except ImportError:
    import config

DATABASE_URL = config.DATABASE_URL

# simulado_web: simulado ou questão comentada de cursinho, aberta na web, com gabarito
# publicado na própria página (não é prova oficial de banca).
FONTES_VALIDAS = {"qconcursos", "quadrix_pdf", "pci", "cebraspe", "prova_pdf", "simulado_web"}

try:
    from . import taxonomia
except ImportError:
    import taxonomia

# Caches em memória para resolução in-flight rápida de materias e conteudos
_CACHE_CONTEUDO_ID: dict[tuple[str, str], int | None] = {}
_CACHE_MATERIA_ID: dict[str, int] = {}


def limpar_cache_conteudos():
    """Limpa caches em memória de conteúdos e matérias."""
    _CACHE_CONTEUDO_ID.clear()
    _CACHE_MATERIA_ID.clear()


# As migrations usam ALTER TABLE, que pede AccessExclusiveLock na tabela
# inteira mesmo com IF NOT EXISTS. Reaplicar isso a cada conectar() enfileira
# locks quando o processo tem mais de uma conexão viva (era o que travava a
# suíte de testes). Rodam uma vez por processo.
_MIGRACOES_APLICADAS = False

SQL_CRIAR = """
CREATE TABLE IF NOT EXISTS questoes (
    id SERIAL PRIMARY KEY,
    id_qc TEXT UNIQUE,
    enunciado TEXT NOT NULL,
    hash_enunciado TEXT UNIQUE NOT NULL,
    content_hash TEXT,
    alternativas TEXT NOT NULL,
    gabarito TEXT,
    comentario TEXT,
    materia TEXT NOT NULL,
    assunto TEXT,
    ano INTEGER,
    prova TEXT,
    fonte TEXT NOT NULL,
    usada_em_simulado INTEGER NOT NULL DEFAULT 0,
    texto_associado TEXT,
    imagens TEXT,
    categoria VARCHAR(255),
    tema VARCHAR(255),
    imagens_urls JSONB DEFAULT '[]'::jsonb
);
CREATE INDEX IF NOT EXISTS idx_questoes_materia_usada ON questoes(materia, usada_em_simulado);
CREATE INDEX IF NOT EXISTS idx_questoes_fonte ON questoes(fonte);
CREATE INDEX IF NOT EXISTS idx_questoes_content_hash ON questoes(content_hash);
CREATE TABLE IF NOT EXISTS progresso_scraper (
    fonte TEXT NOT NULL,
    chave TEXT NOT NULL,
    ultima_pagina INTEGER NOT NULL,
    PRIMARY KEY (fonte, chave)
);
CREATE SEQUENCE IF NOT EXISTS questoes_autorais_id_seq START 900000000;
CREATE TABLE IF NOT EXISTS questoes_autorais (
    id BIGINT PRIMARY KEY DEFAULT nextval('questoes_autorais_id_seq'),
    content_hash TEXT UNIQUE NOT NULL,
    enunciado TEXT NOT NULL,
    alternativas TEXT NOT NULL,
    gabarito TEXT NOT NULL,
    comentario TEXT,
    materia TEXT NOT NULL,
    assunto TEXT,
    concurso TEXT NOT NULL,
    cargos TEXT[] NOT NULL,
    formato TEXT NOT NULL DEFAULT 'multipla_escolha',
    usada_em_simulado INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_autorais_materia ON questoes_autorais(materia, usada_em_simulado);
CREATE TABLE IF NOT EXISTS questoes_edital (
    questao_id INTEGER NOT NULL REFERENCES questoes(id) ON DELETE CASCADE,
    concurso TEXT NOT NULL,
    cargo TEXT NOT NULL,
    materia_edital TEXT NOT NULL,
    PRIMARY KEY (questao_id, concurso, cargo, materia_edital)
);
CREATE INDEX IF NOT EXISTS idx_questoes_edital ON questoes_edital(concurso, cargo, materia_edital);
"""


class _Conexao:
    """Wrapper fino sobre a conexão psycopg2, para manter a API antiga do
    sqlite3.Connection usada em todo o código (con.execute(...).fetchone()/
    fetchall(), con.executemany(...), con.commit(), con.close()).

    Cursores usam RealDictCursor (herdado do cursor_factory da conexão), então
    as linhas suportam dict(linha) e linha["coluna"] como o sqlite3.Row antigo.
    """

    def __init__(self, con):
        self._con = con

    def execute(self, sql, params=None):
        cur = self._con.cursor()
        cur.execute(sql, params or None)
        return cur

    def executemany(self, sql, params_list):
        cur = self._con.cursor()
        cur.executemany(sql, params_list)
        return cur

    def cursor(self, *args, **kwargs):
        return self._con.cursor(*args, **kwargs)

    def commit(self):
        self._con.commit()

    def rollback(self):
        self._con.rollback()

    def close(self):
        self._con.close()


def conectar(caminho=None):
    """Abre conexão com o PostgreSQL e garante que as tabelas existam.

    `caminho` é um parâmetro legado (do tempo do SQLite) mantido só por
    compatibilidade retroativa com chamadas existentes; é ignorado — a
    conexão sempre usa `DATABASE_URL` (de config.py).
    """
    global _MIGRACOES_APLICADAS

    con = _Conexao(psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor))
    # Sem autocommit, um SELECT solto deixa a transação aberta até alguém
    # commitar/fechar; conexão esquecida assim segura lock e trava o próximo
    # ALTER TABLE/TRUNCATE indefinidamente.
    con._con.autocommit = True
    con.execute(SQL_CRIAR)

    if not _MIGRACOES_APLICADAS:
        try:
            from migrations import migration_001, migration_002, migration_003, migration_004

            migration_001.aplicar(con)
            migration_002.aplicar(con)
            migration_003.aplicar(con)
            migration_004.aplicar(con)
            _MIGRACOES_APLICADAS = True
        except ImportError:
            pass  # Migrations not available (should not happen in normal use)

    return con


def normalizar_enunciado(texto):
    return re.sub(r"\s+", " ", texto).strip().lower()


def hash_enunciado(texto):
    return hashlib.sha256(normalizar_enunciado(texto).encode("utf-8")).hexdigest()


def content_hash(enunciado, alternativas):
    """MD5 de enunciado + alternativas serializadas para dedupe rápido."""
    content = (
        normalizar_enunciado(enunciado)
        + "|"
        + json.dumps(alternativas, sort_keys=True, ensure_ascii=False)
    )
    return hashlib.md5(content.encode("utf-8")).hexdigest()


def _inferir_formato(alternativas):
    """Sem a chave "D", não é múltipla escolha: C/E não passa de C e E."""
    if not alternativas or "D" not in alternativas:
        return "certo_errado"
    return "multipla_escolha"


def resolver_conteudo_id(con, materia, categoria):
    """Resolve (materia, categoria) para o id da tabela `conteudos`.

    Usa cache em memória para manter inserções em lote rápidas sem queries repetidas.
    Se a matéria ou categoria ainda não existirem nas tabelas normalizadas,
    cria o registro correspondente.
    """
    if not materia or not categoria or not str(categoria).strip():
        return None

    materia_raw = str(materia).strip()
    categoria_clean = str(categoria).strip()
    chave = (materia_raw, categoria_clean)

    if chave in _CACHE_CONTEUDO_ID:
        return _CACHE_CONTEUDO_ID[chave]

    materia_id = _CACHE_MATERIA_ID.get(materia_raw)
    if materia_id is None:
        norm = taxonomia.normalizar(materia_raw)
        linha = con.execute("SELECT id FROM materias WHERE nome = %s", (materia_raw,)).fetchone()
        if not linha:
            linhas = con.execute("SELECT id, nome FROM materias").fetchall()
            for r in linhas:
                if taxonomia.normalizar(r["nome"]) == norm:
                    linha = r
                    break
        if linha:
            materia_id = linha["id"]
        else:
            cur = con.execute(
                "INSERT INTO materias (nome) VALUES (%s)"
                " ON CONFLICT (nome) DO UPDATE SET nome = EXCLUDED.nome"
                " RETURNING id",
                (materia_raw,),
            )
            materia_id = cur.fetchone()["id"]
        _CACHE_MATERIA_ID[materia_raw] = materia_id

    linha_c = con.execute(
        "SELECT id FROM conteudos WHERE materia_id = %s AND nome = %s",
        (materia_id, categoria_clean),
    ).fetchone()

    if linha_c:
        conteudo_id = linha_c["id"]
    else:
        cur = con.execute(
            "INSERT INTO conteudos (materia_id, nome) VALUES (%s, %s)"
            " ON CONFLICT (materia_id, nome) DO UPDATE SET nome = EXCLUDED.nome"
            " RETURNING id",
            (materia_id, categoria_clean),
        )
        conteudo_id = cur.fetchone()["id"]

    _CACHE_CONTEUDO_ID[chave] = conteudo_id
    return conteudo_id


def salvar_questao(con, q):
    """Insere a questão; retorna True se inseriu, False se já existia (dedupe por content_hash)."""
    fonte = q.get("fonte")
    if fonte not in FONTES_VALIDAS:
        raise ValueError(f"fonte inválida: '{fonte}'. Use {', '.join(sorted(FONTES_VALIDAS))}.")

    # PostgreSQL rejeita 0x00 em text; limpar aqui protege todas as fontes.
    q = sanitizacao.sem_nul(q)
    c_hash = content_hash(q["enunciado"], q["alternativas"])
    # Gabarito "" é ausência de gabarito, não gabarito válido: guardar a string
    # vazia esconderia a questão de sem_gabarito() para sempre.
    gabarito = (q.get("gabarito") or "").strip() or None

    # Verificar se questão com mesmo conteúdo já existe
    existente = con.execute(
        "SELECT id FROM questoes WHERE content_hash = %s",
        (c_hash,),
    ).fetchone()

    if existente:
        return False  # Questão duplicada, ignora

    formato = q.get("formato") or _inferir_formato(q["alternativas"])
    conteudo_id = q.get("conteudo_id")
    if conteudo_id is None and q.get("categoria"):
        conteudo_id = resolver_conteudo_id(con, q.get("materia"), q.get("categoria"))

    try:
        con.execute(
            "INSERT INTO questoes (id_qc, enunciado, hash_enunciado, content_hash, alternativas,"
            " gabarito, comentario, materia, assunto, ano, prova, fonte,"
            " texto_associado, imagens, categoria, tema, imagens_urls,"
            " banca, orgao, cargo, formato, conteudo_id)"
            " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (
                q.get("id_qc"),
                q["enunciado"],
                hash_enunciado(q["enunciado"]),
                c_hash,
                json.dumps(q["alternativas"], ensure_ascii=False),
                gabarito,
                q.get("comentario"),
                q["materia"],
                q.get("assunto"),
                q.get("ano"),
                q.get("prova"),
                fonte,
                q.get("texto_associado"),
                json.dumps(q["imagens"], ensure_ascii=False) if q.get("imagens") else None,
                q.get("categoria"),
                q.get("tema"),
                json.dumps(q.get("imagens_urls", []), ensure_ascii=False),
                q.get("banca"),
                q.get("orgao"),
                q.get("cargo"),
                formato,
                conteudo_id,
            ),
        )
        con.commit()
        return True
    except psycopg2.errors.UniqueViolation:
        con.rollback()  # CRITICAL: evita "current transaction is aborted"
        return False


# O DISTINCT ON exige que o ORDER BY comece pela sua expressão, então um
# RANDOM() ali dentro nunca sorteia nada: cada content_hash tem uma linha só.
# A subquery deduplica e o sorteio acontece do lado de fora.
_SQL_SORTEIO = (
    "SELECT * FROM ("
    "  SELECT DISTINCT ON (content_hash) * FROM questoes WHERE {onde}"
    "   ORDER BY content_hash,"
    "     CASE fonte WHEN 'cebraspe' THEN 1 WHEN 'qconcursos' THEN 2 WHEN 'pci' THEN 3 ELSE 4 END"
    ") AS unicas ORDER BY RANDOM() LIMIT %s"
)

_SQL_SORTEIO_ESTRATIFICADO = (
    "WITH unicas AS ("
    "  SELECT DISTINCT ON (content_hash) * FROM questoes WHERE {onde}"
    "   ORDER BY content_hash,"
    "     CASE fonte WHEN 'cebraspe' THEN 1 WHEN 'qconcursos' THEN 2 WHEN 'pci' THEN 3 ELSE 4 END"
    "),"
    "rankeadas AS ("
    "  SELECT *,"
    "    ROW_NUMBER() OVER (PARTITION BY COALESCE(conteudo_id, 0) ORDER BY RANDOM()) AS _rn"
    "  FROM unicas"
    ")"
    "SELECT * FROM rankeadas ORDER BY _rn, RANDOM() LIMIT %s"
)


# Questão que cita parágrafo ou "o texto" e não trouxe o texto não dá para
# responder. Fica de fora de qualquer sorteio, de qualquer fonte: é o que fazia
# 6 das 10 questões de Português de um simulado saírem impossíveis.
_RX_CITA_PARAGRAFO = r"[0-9]+ *[oº°] *§|§ *[0-9]"
_RX_CITA_TEXTO = (
    r"\m(o|no|do|ao|pelo|deste|desse|neste|nesse) texto\M(?! claro)|\marticulista\M"
    r"|\m(o|do|a|da) autora?\M|informa[cç][oõ]es textuais|quadrinho|tirinha|\mcharge\M|cartum"
    r"|\mexcerto\M|\mfragmento\M|\mthe text\M"
)
_SEM_TEXTO_AUSENTE = (
    "(COALESCE(texto_associado, '') <> ''"
    f" OR NOT (enunciado ~* '{_RX_CITA_PARAGRAFO}'"
    f" OR (materia = 'Língua Portuguesa' AND enunciado ~* '{_RX_CITA_TEXTO}')))"
)


def _sortear(
    con,
    materia,
    quantidade,
    usadas,
    banca=None,
    orgao=None,
    cargo=None,
    formato=None,
    conteudo_ids=None,
    estratificado=False,
    temas=None,
    fonte=None,
    opcoes=None,
    com_gabarito=None,
):
    """Sorteia `quantidade` questões distintas por conteúdo, em ordem aleatória ou estratificada."""
    if quantidade <= 0:
        return []
    if conteudo_ids is not None and len(conteudo_ids) == 0:
        return []

    onde = ["materia=%s", "usada_em_simulado=%s", "content_hash IS NOT NULL", _SEM_TEXTO_AUSENTE]
    params = [materia, usadas]
    filtros = (("banca", banca), ("orgao", orgao), ("cargo", cargo), ("formato", formato))
    for coluna, valor in filtros:
        if valor:
            if coluna in ("banca", "orgao", "cargo"):
                onde.append(f"{coluna} ILIKE %s")
                params.append(f"%{valor}%")
            else:
                onde.append(f"{coluna}=%s")
                params.append(valor)

    if conteudo_ids is not None:
        onde.append("conteudo_id = ANY(%s)")
        params.append(list(conteudo_ids))

    if com_gabarito is not None:
        onde.append("COALESCE(gabarito, '') " + ("<> ''" if com_gabarito else "= ''"))
    if temas:
        onde.append("tema = ANY(%s)")
        params.append(list(temas))
    if fonte:
        onde.append("fonte = %s")
        params.append(fonte)
    # Prova de 4 alternativas não aceita questão com (E), e vice-versa.
    if opcoes == 4:
        onde.append("alternativas::jsonb ? 'D' AND NOT alternativas::jsonb ? 'E'")
    elif opcoes == 5:
        onde.append("alternativas::jsonb ? 'E'")

    params.append(quantidade)
    template = _SQL_SORTEIO_ESTRATIFICADO if estratificado else _SQL_SORTEIO
    sql = template.format(onde=" AND ".join(onde))

    linhas = [dict(linha) for linha in con.execute(sql, tuple(params)).fetchall()]
    for linha in linhas:
        linha.pop("_rn", None)
    return linhas


def sortear_questoes(
    con,
    materia,
    quantidade,
    banca=None,
    orgao=None,
    cargo=None,
    formato=None,
    conteudo_ids=None,
    estratificado=False,
    temas=None,
    fonte=None,
    opcoes=None,
):
    """Sorteia questões inéditas, deduplicadas por conteúdo.

    Se não houver inéditas suficientes, avisa e completa com repetidas.
    Se `conteudo_ids` for passado ou `estratificado=True`, distribui as questões
    equitativamente entre os tópicos (conteudos) disponíveis.

    Args:
        con: Conexão com o banco
        materia: Matéria/disciplina para filtro
        quantidade: Número de questões desejadas
        banca: Nome da banca examinadora (opcional, ex: "Instituto Quadrix")
        orgao: Órgão/concurso (opcional, ex: "SEDES/DF")
        cargo: Cargo (opcional, ex: "Policial Rodoviário Federal")
        formato: "certo_errado" ou "multipla_escolha" (opcional)
        conteudo_ids: Lista de IDs de conteudos para restringir o sorteio (opcional)
        estratificado: Se True, equilibra seleção entre conteudos da matéria
        temas: Restringe a estes valores de `tema` (opcional)
        fonte: Restringe a esta fonte (opcional)
        opcoes: 4 ou 5 alternativas exatas (opcional)
    """
    if conteudo_ids is not None and not estratificado:
        estratificado = True

    # Primeiro quem tem resposta: 17.497 das 17.498 questões do QConcursos estão sem
    # gabarito, e simulado sem resposta não dá para corrigir. Questão sem gabarito só
    # entra quando não há outra, para não esvaziar matérias que só existem no QC.
    questoes = []
    repetidas = 0
    for com_gabarito, usadas in ((True, 0), (True, 1), (False, 0), (False, 1)):
        faltam = quantidade - len(questoes)
        if faltam <= 0:
            break
        achadas = _sortear(
            con,
            materia,
            faltam,
            usadas,
            banca,
            orgao,
            cargo,
            formato,
            conteudo_ids=conteudo_ids,
            estratificado=estratificado,
            temas=temas,
            fonte=fonte,
            opcoes=opcoes,
            com_gabarito=com_gabarito,
        )
        if usadas:
            repetidas += len(achadas)
        questoes += achadas
    if repetidas:
        print(
            f"Aviso: só {len(questoes) - repetidas} questões inéditas de {materia};"
            f" completando com {repetidas} repetidas."
        )

    for q in questoes:
        if isinstance(q.get("alternativas"), str):
            q["alternativas"] = json.loads(q["alternativas"])
        if isinstance(q.get("imagens"), str) and q["imagens"]:
            q["imagens"] = json.loads(q["imagens"])
        elif not q.get("imagens"):
            q["imagens"] = []
    return questoes


def marcar_usadas(con, ids):
    autorais = [(i,) for i in ids if i >= PRIMEIRO_ID_AUTORAL]
    reais = [(i,) for i in ids if i < PRIMEIRO_ID_AUTORAL]
    con.executemany("UPDATE questoes SET usada_em_simulado=1 WHERE id=%s", reais)
    con.executemany("UPDATE questoes_autorais SET usada_em_simulado=1 WHERE id=%s", autorais)
    con.commit()


def zerar_usadas(con):
    con.execute("UPDATE questoes SET usada_em_simulado=0")
    con.execute("UPDATE questoes_autorais SET usada_em_simulado=0")
    con.commit()


# ---------------------------------------------------------------------------
# Questões autorais: escritas a partir do edital, sem gabarito oficial de banca.
#
# Moram em tabela própria de propósito. Na mesma tabela, cada consulta existente
# (sorteio, estatística, dedupe, simulado) precisaria lembrar de excluí-las, e
# uma que esquecesse entregaria questão inventada como se fosse de prova. Aqui,
# só entram quando alguém pede. Os ids começam em PRIMEIRO_ID_AUTORAL e nunca
# colidem com os de `questoes`.
# ---------------------------------------------------------------------------
PRIMEIRO_ID_AUTORAL = 900_000_000
ROTULO_AUTORAL = "Questão autoral (não oficial)"


def salvar_autoral(con, q):
    """Grava ou atualiza uma questão autoral; devolve True se ela é nova."""
    c_hash = content_hash(q["enunciado"], q["alternativas"])
    linha = con.execute(
        "INSERT INTO questoes_autorais (content_hash, enunciado, alternativas, gabarito,"
        " comentario, materia, assunto, concurso, cargos)"
        " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)"
        " ON CONFLICT (content_hash) DO UPDATE SET gabarito=excluded.gabarito,"
        " comentario=excluded.comentario, materia=excluded.materia, assunto=excluded.assunto,"
        " concurso=excluded.concurso, cargos=excluded.cargos"
        " RETURNING (xmax = 0) AS nova",
        (
            c_hash,
            q["enunciado"],
            json.dumps(q["alternativas"], ensure_ascii=False),
            q["gabarito"],
            q.get("comentario"),
            q["materia"],
            q.get("assunto"),
            q["concurso"],
            list(q["cargos"]),
        ),
    ).fetchone()
    con.commit()
    return bool(linha["nova"])


def materias_autorais(con, cargo=None):
    """Nomes das matérias com questão autoral, opcionalmente só as de um cargo."""
    if cargo:
        cur = con.execute(
            "SELECT DISTINCT materia FROM questoes_autorais WHERE %s = ANY(cargos)"
            " ORDER BY materia",
            (cargo,),
        )
    else:
        cur = con.execute("SELECT DISTINCT materia FROM questoes_autorais ORDER BY materia")
    return [linha["materia"] for linha in cur.fetchall()]


def resumo_autorais(con):
    """Total de questões autorais e quantas há por matéria."""
    linhas = con.execute(
        "SELECT materia, COUNT(*) AS n FROM questoes_autorais GROUP BY materia ORDER BY materia"
    ).fetchall()
    por_materia = {linha["materia"]: linha["n"] for linha in linhas}
    return {"total": sum(por_materia.values()), "por_materia": por_materia}


def sortear_autorais(con, materia, quantidade, cargo=None):
    """Sorteia autorais, inéditas primeiro. O dict tem o formato de `sortear_questoes`."""
    if quantidade <= 0:
        return []
    onde = "materia=%s" + (" AND %s = ANY(cargos)" if cargo else "")
    params = [materia, cargo] if cargo else [materia]
    linhas = con.execute(
        f"SELECT * FROM questoes_autorais WHERE {onde}"
        " ORDER BY usada_em_simulado, RANDOM() LIMIT %s",
        (*params, quantidade),
    ).fetchall()
    questoes = []
    for linha in linhas:
        q = dict(linha)
        q["alternativas"] = json.loads(q["alternativas"])
        q.update(fonte="autoral", banca=ROTULO_AUTORAL, imagens=[])
        q.pop("cargos", None)
        questoes.append(q)
    return questoes


def obter_progresso(con, fonte, chave):
    linha = con.execute(
        "SELECT ultima_pagina FROM progresso_scraper WHERE fonte=%s AND chave=%s", (fonte, chave)
    ).fetchone()
    return linha["ultima_pagina"] if linha else 0


def salvar_progresso(con, fonte, chave, pagina):
    con.execute(
        "INSERT INTO progresso_scraper (fonte, chave, ultima_pagina) VALUES (%s,%s,%s)"
        " ON CONFLICT (fonte, chave) DO UPDATE SET ultima_pagina=excluded.ultima_pagina",
        (fonte, chave, pagina),
    )
    con.commit()


def sem_gabarito(con):
    linhas = con.execute(
        "SELECT * FROM questoes WHERE (gabarito IS NULL OR gabarito = '') AND id_qc IS NOT NULL"
    ).fetchall()
    return [dict(linha) for linha in linhas]


def atualizar_gabarito(con, id_qc, gabarito, comentario=None):
    con.execute(
        "UPDATE questoes SET gabarito=%s, comentario=%s WHERE id_qc=%s",
        (gabarito, comentario, id_qc),
    )
    con.commit()


def completar_texto_associado(con, id_qc, texto, imagens):
    """Preenche texto/imagens de uma questão já salva que ainda não os tinha."""
    if not id_qc or (not texto and not imagens):
        return False
    cur = con.execute(
        "UPDATE questoes SET texto_associado=%s, imagens=%s WHERE id_qc=%s"
        " AND (texto_associado IS NULL OR texto_associado='')"
        " AND (imagens IS NULL OR imagens='')",
        (texto or None, json.dumps(imagens, ensure_ascii=False) if imagens else None, id_qc),
    )
    con.commit()
    return cur.rowcount > 0


def estatisticas(con):
    """Por matéria: total, inéditas, usadas e sem gabarito."""
    linhas = con.execute(
        "SELECT materia, COUNT(*) total,"
        " SUM(CASE WHEN usada_em_simulado=0 THEN 1 ELSE 0 END) ineditas,"
        " SUM(usada_em_simulado) usadas,"
        " SUM(CASE WHEN gabarito IS NULL OR gabarito = '' THEN 1 ELSE 0 END) sem_gabarito"
        " FROM questoes GROUP BY materia ORDER BY materia"
    ).fetchall()
    return {
        linha["materia"]: {
            "total": linha["total"],
            "ineditas": linha["ineditas"],
            "usadas": linha["usadas"],
            "sem_gabarito": linha["sem_gabarito"],
        }
        for linha in linhas
    }


# ---------------------------------------------------------------------------
# Questões reais ligadas a uma matéria de um edital.
#
# `questoes.materia` diz só "Informática", e isso não separa "DevOps" de "Qualidade
# e Testes". Este vínculo vem de auditoria por matéria e por cargo, e quando existe
# manda no sorteio daquela matéria: faltou questão, sai lacuna, não outro assunto.
# ---------------------------------------------------------------------------
def vincular_questao(con, questao_id, concurso, cargo, materia_edital):
    """Liga uma questão real a uma matéria do edital; repetir não duplica."""
    con.execute(
        "INSERT INTO questoes_edital (questao_id, concurso, cargo, materia_edital)"
        " VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
        (questao_id, concurso, cargo, materia_edital),
    )
    con.commit()


def materias_vinculadas(con, concurso, cargo):
    """Matérias do edital que têm questões ligadas a elas neste cargo."""
    linhas = con.execute(
        "SELECT DISTINCT materia_edital FROM questoes_edital WHERE concurso=%s AND cargo=%s",
        (concurso, cargo),
    ).fetchall()
    return {linha["materia_edital"] for linha in linhas}


def sortear_vinculadas(con, concurso, cargo, materia_edital, quantidade, banca=None, opcoes=None):
    """Sorteia as questões ligadas à matéria, com o nome do edital em `materia`.

    A ordem prefere inéditas, depois o número de alternativas do edital, depois a
    banca do concurso. São preferências, não filtros: com pouca questão na matéria,
    vale mais uma de outra banca ou com 4 alternativas do que uma lacuna.
    """
    if quantidade <= 0:
        return []
    alternativas_certas = {
        4: "q.alternativas::jsonb ? 'D' AND NOT q.alternativas::jsonb ? 'E'",
        5: "q.alternativas::jsonb ? 'E'",
    }.get(opcoes, "q.id > 0")  # PostgreSQL recusa constante no ORDER BY
    linhas = con.execute(
        "SELECT q.* FROM questoes q JOIN questoes_edital v ON v.questao_id = q.id"
        " WHERE v.concurso=%s AND v.cargo=%s AND v.materia_edital=%s"
        " AND COALESCE(q.gabarito, '') <> '' AND q.content_hash IS NOT NULL"
        f" AND {_SEM_TEXTO_AUSENTE}"
        f" ORDER BY q.usada_em_simulado, ({alternativas_certas}) DESC,"
        " (COALESCE(q.banca, '') ILIKE %s) DESC, RANDOM() LIMIT %s",
        (concurso, cargo, materia_edital, f"%{banca or ''}%" if banca else "", quantidade),
    ).fetchall()
    questoes = []
    for linha in linhas:
        q = dict(linha)
        q["alternativas"] = json.loads(q["alternativas"])
        q["imagens"] = json.loads(q["imagens"]) if q.get("imagens") else []
        q["materia"] = materia_edital
        questoes.append(q)
    return questoes


# ---------------------------------------------------------------------------
# Contagens para o site avisar o que vai faltar antes de gerar o simulado.
# Seguem os mesmos critérios dos sorteios acima, para o aviso bater com o resultado.
# ---------------------------------------------------------------------------
_CONTAGEM = (
    "COUNT(DISTINCT q.content_hash) AS total, COUNT(DISTINCT q.content_hash)"
    " FILTER (WHERE COALESCE(q.gabarito, '') <> '') AS com_gabarito"
)


def contar_questoes(con, materia, temas=None, fonte=None, orgao=None, formato=None, opcoes=None):
    """Quantas questões distintas a matéria tem, com e sem gabarito."""
    onde = ["q.materia=%s", "q.content_hash IS NOT NULL", _SEM_TEXTO_AUSENTE]
    params = [materia]
    if temas:
        onde.append("q.tema = ANY(%s)")
        params.append(list(temas))
    if fonte:
        onde.append("q.fonte = %s")
        params.append(fonte)
    if orgao:
        onde.append("q.orgao ILIKE %s")
        params.append(f"%{orgao}%")
    if formato:
        onde.append("q.formato = %s")
        params.append(formato)
    if opcoes == 4:
        onde.append("q.alternativas::jsonb ? 'D' AND NOT q.alternativas::jsonb ? 'E'")
    elif opcoes == 5:
        onde.append("q.alternativas::jsonb ? 'E'")
    linha = con.execute(
        f"SELECT {_CONTAGEM} FROM questoes q WHERE {' AND '.join(onde)}", tuple(params)
    ).fetchone()
    return {"total": linha["total"], "com_gabarito": linha["com_gabarito"]}


def contar_vinculadas(con, concurso, cargo, materia_edital):
    """Quantas questões estão ligadas à matéria do edital neste cargo."""
    linha = con.execute(
        f"SELECT {_CONTAGEM} FROM questoes q JOIN questoes_edital v ON v.questao_id = q.id"
        " WHERE v.concurso=%s AND v.cargo=%s AND v.materia_edital=%s"
        f" AND q.content_hash IS NOT NULL AND {_SEM_TEXTO_AUSENTE}",
        (concurso, cargo, materia_edital),
    ).fetchone()
    return {"total": linha["total"], "com_gabarito": linha["com_gabarito"]}


def contar_autorais(con, materia, cargo=None):
    """Quantas questões autorais a matéria tem, opcionalmente só as de um cargo."""
    onde = "materia=%s" + (" AND %s = ANY(cargos)" if cargo else "")
    params = (materia, cargo) if cargo else (materia,)
    return con.execute(
        f"SELECT COUNT(*) AS n FROM questoes_autorais WHERE {onde}", params
    ).fetchone()["n"]
