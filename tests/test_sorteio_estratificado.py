"""Testes para resolução in-flight de conteudo_id, sorteio estratificado e mapeamento de editais."""

import db
from simulados import por_edital


def _questao_teste(id_qc, materia, categoria, enunciado="Enunciado de teste"):
    return {
        "id_qc": id_qc,
        "enunciado": f"{enunciado} {id_qc}",
        "alternativas": {"A": "Opção A", "B": "Opção B", "C": "Opção C", "D": "Opção D"},
        "gabarito": "A",
        "materia": materia,
        "categoria": categoria,
        "fonte": "qconcursos",
    }


def test_resolver_conteudo_id_existente():
    con = db.conectar()
    db.limpar_cache_conteudos()
    # Pega uma matéria e categoria existentes do banco
    linha = con.execute(
        "SELECT c.id, c.nome as categoria, m.nome as materia FROM conteudos c"
        " JOIN materias m ON c.materia_id = m.id LIMIT 1"
    ).fetchone()
    assert linha is not None

    resolvido_id = db.resolver_conteudo_id(con, linha["materia"], linha["categoria"])
    assert resolvido_id == linha["id"]


def test_resolver_conteudo_id_cria_quando_inexistente():
    con = db.conectar()
    db.limpar_cache_conteudos()
    mat = "Matéria Teste Inexistente XYZ"
    cat = "Tópico Teste Inexistente ABC"

    novo_id = db.resolver_conteudo_id(con, mat, cat)
    assert novo_id is not None

    # Verifica se de fato existe no banco
    linha = con.execute(
        "SELECT c.id FROM conteudos c JOIN materias m ON c.materia_id = m.id"
        " WHERE m.nome = %s AND c.nome = %s",
        (mat, cat),
    ).fetchone()
    assert linha is not None
    assert linha["id"] == novo_id


def test_resolver_conteudo_id_cache():
    con = db.conectar()
    db.limpar_cache_conteudos()
    mat = "Direito Constitucional"
    cat = "Direitos Individuais"

    id1 = db.resolver_conteudo_id(con, mat, cat)
    assert (mat, cat) in db._CACHE_CONTEUDO_ID
    id2 = db.resolver_conteudo_id(con, mat, cat)
    assert id1 == id2


def test_resolver_conteudo_id_vazio():
    con = db.conectar()
    assert db.resolver_conteudo_id(con, "Direito Penal", None) is None
    assert db.resolver_conteudo_id(con, "Direito Penal", "") is None
    assert db.resolver_conteudo_id(con, None, "Categoria") is None


def test_salvar_questao_preenche_conteudo_id_em_voo():
    con = db.conectar()
    q = _questao_teste("Q_INFLIGHT_1", "Direito Penal", "Crimes contra a Pessoa")
    inseriu = db.salvar_questao(con, q)
    if not inseriu:
        # Se já existia, atualiza content_hash com enunciado único
        q["enunciado"] = "Enunciado único inflight teste 12345"
        db.salvar_questao(con, q)

    linha = con.execute(
        "SELECT q.conteudo_id, c.nome as cat FROM questoes q"
        " JOIN conteudos c ON q.conteudo_id = c.id WHERE q.id_qc = %s",
        (q["id_qc"],),
    ).fetchone()
    assert linha is not None
    assert linha["conteudo_id"] is not None
    assert linha["cat"] == "Crimes contra a Pessoa"


def test_sortear_questoes_estratificado_distribui_topicos():
    con = db.conectar()
    mat = "Matéria Estratificada Teste"
    # Criar 3 tópicos com 2 questões cada
    for t_idx, topic in enumerate(["Topico_A", "Topico_B", "Topico_C"]):
        for q_idx in range(2):
            q = _questao_teste(
                f"Q_ESTRAT_{t_idx}_{q_idx}",
                mat,
                topic,
                enunciado=f"Questão sobre {topic} #{q_idx}",
            )
            db.salvar_questao(con, q)

    # Sortear 3 questões estratificadas: deve vir 1 de cada tópico
    sorteadas = db.sortear_questoes(con, mat, 3, estratificado=True)
    assert len(sorteadas) == 3
    topicos_sorteados = {q["categoria"] for q in sorteadas}
    assert topicos_sorteados == {"Topico_A", "Topico_B", "Topico_C"}


def test_sortear_questoes_filtra_por_conteudo_ids():
    con = db.conectar()
    mat = "Matéria Filtro Teste"
    q_a = _questao_teste("Q_FILTRO_A", mat, "Topico_A", "Questão A")
    q_b = _questao_teste("Q_FILTRO_B", mat, "Topico_B", "Questão B")
    q_c = _questao_teste("Q_FILTRO_C", mat, "Topico_C", "Questão C")
    db.salvar_questao(con, q_a)
    db.salvar_questao(con, q_b)
    db.salvar_questao(con, q_c)

    c_a = db.resolver_conteudo_id(con, mat, "Topico_A")
    c_b = db.resolver_conteudo_id(con, mat, "Topico_B")

    # Pedir apenas questoes de Topico_A e Topico_B
    sorteadas = db.sortear_questoes(con, mat, 2, conteudo_ids=[c_a, c_b])
    assert len(sorteadas) == 2
    for q in sorteadas:
        assert q["conteudo_id"] in (c_a, c_b)


def test_sortear_questoes_conteudo_ids_vazio_retorna_vazio():
    con = db.conectar()
    sorteadas = db.sortear_questoes(con, "Direito Penal", 5, conteudo_ids=[])
    assert sorteadas == []


def test_por_edital_montar_com_mapeamento_pmdf():
    con = db.conectar()
    # Salvar questões para as matérias mapeadas
    q1 = _questao_teste(
        "Q_DPM_1", "Direito Penal Militar", "Crime Militar", "Crime militar em tempo de paz"
    )
    q2 = _questao_teste(
        "Q_DPM_2", "Direito Penal Militar", "Teoria da Pena", "Aplicação da pena militar"
    )
    q3 = _questao_teste(
        "Q_DPPM_1",
        "Direito Processual Penal Militar",
        "Inquérito Policial Militar - IPM",
        "Do IPM e suas formalidades",
    )
    q4 = _questao_teste(
        "Q_DPPM_2",
        "Direito Processual Penal Militar",
        "Processo Penal Militar",
        "Procedimento ordinário na JM",
    )
    for q in (q1, q2, q3, q4):
        db.salvar_questao(con, q)

    pesos = {
        "Noções de Direito Penal Militar": 2,
        "Noções de Direito Processual Penal Militar": 2,
    }
    sim = por_edital.montar(
        con,
        pesos,
        quantidade=4,
        concurso="pmdf",
        cargo="Soldado Policial Militar",
    )
    assert len(sim.questoes) == 4
    # Verifica que buracos do edital foram identificados
    assert "Noções de Direito Penal Militar" in sim.buracos_edital
    assert len(sim.buracos_edital["Noções de Direito Penal Militar"]) > 0
    assert "Noções de Direito Processual Penal Militar" in sim.buracos_edital
    # E que as questões sorteadas respeitam os conteudos mapeados
    for q in sim.questoes:
        assert q["categoria"] in (
            "Crime Militar",
            "Teoria da Pena",
            "Inquérito Policial Militar - IPM",
            "Processo Penal Militar",
        )


