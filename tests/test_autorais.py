"""Questões autorais: moram à parte e só aparecem quando alguém pede."""

import pytest
from fastapi.testclient import TestClient

import db
from scrapers.autorais import parser
from simulados import por_edital
from simulados.gerador_multibanca import GeradorSimuladoMultiBanca

CARGO = "Cargo 3: Informática - Banco de Dados"
ARQUIVO = """#Bancos de Dados NoSQL

@1.1|B|Justificativa da primeira.
Enunciado da primeira
em duas linhas?
A) um
B) dois
C) tres
D) quatro
E) cinco

@1.2|Z|Gabarito inválido é ignorado.
Enunciado sem resposta?
A) um
B) dois
C) tres
D) quatro
E) cinco
"""


def _autoral(n: int, materia: str = "Bancos de Dados NoSQL", cargos: tuple = (CARGO,)) -> dict:
    return {
        "enunciado": f"Enunciado autoral {n}?",
        "alternativas": {"A": "a", "B": "b", "C": "c", "D": "d", "E": "e"},
        "gabarito": "A",
        "comentario": f"Porque sim {n}.",
        "materia": materia,
        "assunto": "1.1",
        "concurso": "dpdf",
        "cargos": list(cargos),
    }


def _real(n: int, materia: str = "Língua Portuguesa", **extra) -> dict:
    return {
        "id_qc": f"R{n}",
        "enunciado": f"Enunciado real número {n} de {materia}?",
        "alternativas": {"A": "a", "B": "b", "C": "c", "D": "d"},
        "gabarito": "A",
        "materia": materia,
        "fonte": "pci",
        **extra,
    }


@pytest.fixture
def con():
    conexao = db.conectar()
    yield conexao
    conexao.close()


def test_parser_le_o_formato_e_ignora_gabarito_invalido():
    questoes = parser.extrair_questoes(ARQUIVO)
    assert len(questoes) == 1
    q = questoes[0]
    assert q["materia"] == "Bancos de Dados NoSQL"
    assert q["assunto"] == "1.1"
    assert q["gabarito"] == "B"
    assert q["enunciado"] == "Enunciado da primeira\nem duas linhas?"
    assert list(q["alternativas"]) == ["A", "B", "C", "D", "E"]


def test_salvar_e_idempotente_e_nao_toca_na_tabela_de_questoes(con):
    assert db.salvar_autoral(con, _autoral(1)) is True
    assert db.salvar_autoral(con, _autoral(1)) is False
    assert db.resumo_autorais(con)["total"] == 1
    assert con.execute("SELECT COUNT(*) AS n FROM questoes").fetchone()["n"] == 0


def test_sorteio_normal_nunca_devolve_autoral(con):
    db.salvar_autoral(con, _autoral(1))
    assert db.sortear_questoes(con, "Bancos de Dados NoSQL", 5) == []


def test_edital_sem_o_pedido_deixa_lacuna_em_vez_de_usar_autoral(con):
    db.salvar_autoral(con, _autoral(1))
    sim = por_edital.montar(con, {"Bancos de Dados NoSQL": 1}, cargo=CARGO)
    assert sim.questoes == []
    assert sim.lacunas == {"Bancos de Dados NoSQL": 1}


def test_edital_com_o_pedido_completa_com_autoral_e_marca_a_origem(con):
    db.salvar_autoral(con, _autoral(1))
    sim = por_edital.montar(con, {"Bancos de Dados NoSQL": 1}, cargo=CARGO, incluir_autorais=True)
    assert len(sim.questoes) == 1
    q = sim.questoes[0]
    assert q["fonte"] == "autoral"
    assert q["banca"] == db.ROTULO_AUTORAL
    assert q["alternativas"]["A"] == "a"


def test_questao_real_vem_antes_da_autoral(con):
    db.salvar_questao(con, _real(1, "Bancos de Dados NoSQL"))
    db.salvar_autoral(con, _autoral(1))
    sim = por_edital.montar(con, {"Bancos de Dados NoSQL": 2}, cargo=CARGO, incluir_autorais=True)
    assert [q["fonte"] for q in sim.questoes] == ["pci", "autoral"]


def test_autoral_de_outro_cargo_nao_entra(con):
    db.salvar_autoral(con, _autoral(1, cargos=("Cargo 4",)))
    sim = por_edital.montar(con, {"Bancos de Dados NoSQL": 1}, cargo=CARGO, incluir_autorais=True)
    assert sim.questoes == []


def test_marcar_usadas_separa_as_duas_tabelas(con):
    db.salvar_questao(con, _real(1))
    db.salvar_autoral(con, _autoral(1))
    real = db.sortear_questoes(con, "Língua Portuguesa", 1)[0]["id"]
    autoral = db.sortear_autorais(con, "Bancos de Dados NoSQL", 1)[0]["id"]
    assert autoral >= db.PRIMEIRO_ID_AUTORAL > real

    db.marcar_usadas(con, [real, autoral])
    usada = "SELECT usada_em_simulado AS u FROM {} WHERE id=%s"
    assert con.execute(usada.format("questoes"), (real,)).fetchone()["u"] == 1
    assert con.execute(usada.format("questoes_autorais"), (autoral,)).fetchone()["u"] == 1

    db.zerar_usadas(con)
    assert con.execute(usada.format("questoes_autorais"), (autoral,)).fetchone()["u"] == 0


def test_pdf_traz_rotulo_gabarito_e_justificativa(con, tmp_path):
    import pdfplumber

    db.salvar_autoral(con, _autoral(1))
    questoes = db.sortear_autorais(con, "Bancos de Dados NoSQL", 1)
    saida = GeradorSimuladoMultiBanca("multipla_escolha", con=con).gerar(
        1, str(tmp_path / "a.pdf"), questoes=questoes
    )
    with pdfplumber.open(saida) as pdf:
        texto = " ".join(pagina.extract_text() or "" for pagina in pdf.pages)
    assert "autoral (não oficial)" in texto
    assert "GABARITO" in texto
    assert "01 - A" in texto
    assert "Porque sim 1." in texto


def test_pdf_imprime_o_texto_base_uma_vez_por_grupo(con, tmp_path):
    import pdfplumber

    texto_base = "Primeiro parágrafo do texto.\nSegundo parágrafo do texto."
    questoes = [
        {
            **_real(n),
            "id": None,
            "texto_associado": texto_base,
            "alternativas": {"A": "a", "B": "b"},
        }
        for n in (1, 2)
    ]
    saida = GeradorSimuladoMultiBanca("multipla_escolha", con=con).gerar(
        2, str(tmp_path / "t.pdf"), questoes=questoes
    )
    with pdfplumber.open(saida) as pdf:
        texto = " ".join(pagina.extract_text() or "" for pagina in pdf.pages)
    assert texto.count("Segundo parágrafo do texto.") == 1


def test_sorteio_descarta_questao_que_cita_texto_ausente(con):
    db.salvar_questao(con, _real(1, enunciado="A vírgula em “casa” (4º§) indica o quê?"))
    db.salvar_questao(con, _real(2, enunciado="Segundo o que se afirma no texto, é correto?"))
    db.salvar_questao(con, _real(3, enunciado="Qual a função da crase?"))
    db.salvar_questao(con, _real(5, enunciado="No 5º quadrinho, o termo indica?"))
    db.salvar_questao(con, _real(6, enunciado="De acordo com as informações textuais, é correto?"))
    com_texto = _real(
        4, enunciado="Conforme o (2º§), o autor defende?", texto_associado="Um texto."
    )
    db.salvar_questao(con, com_texto)

    ids = {q["id_qc"] for q in db.sortear_questoes(con, "Língua Portuguesa", 10)}
    assert ids == {"R3", "R4"}


def test_texto_claro_de_criptografia_nao_e_texto_ausente(con):
    q = _real(1, "Língua Portuguesa", enunciado="Em cifras, o que é feito no texto claro?")
    db.salvar_questao(con, q)
    assert len(db.sortear_questoes(con, "Língua Portuguesa", 1)) == 1


def test_sorteio_prefere_questao_com_gabarito(con):
    db.salvar_questao(con, _real(1, gabarito=""))
    db.salvar_questao(con, _real(2))
    assert [q["id_qc"] for q in db.sortear_questoes(con, "Língua Portuguesa", 1)] == ["R2"]
    # Sem gabarito só entra para completar, depois até das repetidas.
    db.marcar_usadas(con, [db.sortear_questoes(con, "Língua Portuguesa", 1)[0]["id"]])
    ordem = [q["id_qc"] for q in db.sortear_questoes(con, "Língua Portuguesa", 2)]
    assert ordem == ["R2", "R1"]


def test_filtro_de_quatro_alternativas(con):
    db.salvar_questao(con, _real(1))
    cinco = {"A": "a", "B": "b", "C": "c", "D": "d", "E": "e"}
    db.salvar_questao(con, _real(2, alternativas=cinco))
    assert {q["id_qc"] for q in db.sortear_questoes(con, "Língua Portuguesa", 5, opcoes=4)} == {
        "R1"
    }
    assert {q["id_qc"] for q in db.sortear_questoes(con, "Língua Portuguesa", 5, opcoes=5)} == {
        "R2"
    }


def test_selecao_separa_por_tema_e_fonte_e_lacuna_nao_vira_outra_cidade(con):
    db.salvar_questao(con, _real(1, "Informática", tema="banco-de-dados", fonte="prova_pdf"))
    db.salvar_questao(con, _real(2, "Informática", tema="editores-de-texto", fonte="pci"))
    db.salvar_questao(con, _real(3, "Legislação Específica", orgao="Pref. Barbacena/MG"))
    selecao = {
        "Do Cargo": {
            "materias": ["Informática"],
            "fonte": "prova_pdf",
            "temas": ["banco-de-dados"],
        },
        "Básica": {"materias": ["Informática"], "fonte": "pci", "temas": ["editores-de-texto"]},
        "Legislação Específica": {"materias": ["Legislação Específica"], "orgao": "Cristalina"},
    }
    sim = por_edital.montar(
        con, {"Do Cargo": 1, "Básica": 1, "Legislação Específica": 1}, selecao=selecao, banca="X"
    )
    assert [q["id_qc"] for q in sim.questoes] == ["R1", "R2"]
    assert sim.lacunas == {"Legislação Específica": 1}


def test_materia_sem_acervo_vira_lacuna_mesmo_com_questao_de_nome_parecido(con):
    db.salvar_questao(con, _real(1, "Legislação Específica"))
    selecao = {"Legislação Específica": {"sem_acervo": True}}
    sim = por_edital.montar(con, {"Legislação Específica": 2}, selecao=selecao)
    assert sim.questoes == []
    assert sim.lacunas == {"Legislação Específica": 2}


def test_api_gera_por_materia_so_com_o_pedido(con, tmp_path, monkeypatch):
    # Importado aqui: `web_api` mexe no sys.path, e no topo do arquivo isso duplicaria
    # o módulo `db` para os testes do coletor, que são coletados depois deste.
    import web_api

    monkeypatch.setattr(web_api, "PASTA_SIMULADOS", tmp_path)
    db.salvar_autoral(con, _autoral(1))
    cliente = TestClient(web_api.app)
    corpo = {
        "modo": "materia",
        "materia": "Bancos de Dados NoSQL",
        "quantidade": 1,
        "formato": "multipla_escolha",
    }

    assert cliente.post("/api/v2/simulado/gerar", json=corpo).status_code == 404

    r = cliente.post("/api/v2/simulado/gerar", json={**corpo, "incluir_autorais": True})
    assert r.status_code == 200
    assert r.json()["autorais_usadas"] == 1
    assert r.json()["arquivo"].endswith("_com_autorais.pdf")


def test_api_lista_materias_autorais_so_quando_pedido(con):
    import web_api

    db.salvar_autoral(con, _autoral(1))
    cliente = TestClient(web_api.app)
    assert "Bancos de Dados NoSQL" not in cliente.get("/api/materias/todas").json()
    assert (
        "Bancos de Dados NoSQL" in cliente.get("/api/materias/todas?incluir_autorais=true").json()
    )
    assert cliente.get("/api/autorais/resumo").json()["total"] == 1


def test_vinculo_manda_na_materia_e_usa_o_nome_do_edital(con):
    db.salvar_questao(con, _real(1, "Informática"))
    db.salvar_questao(con, _real(2, "Informática"))
    ligada = con.execute("SELECT id FROM questoes WHERE id_qc='R1'").fetchone()["id"]
    db.vincular_questao(con, ligada, "dpdf", CARGO, "DevOps e Entrega de Software")

    sim = por_edital.montar(
        con, {"DevOps e Entrega de Software": 2}, cargo=CARGO, concurso_vinculos="dpdf"
    )
    # Só a ligada entra: a outra é de Informática, mas ninguém disse que é de DevOps.
    assert [q["id_qc"] for q in sim.questoes] == ["R1"]
    assert sim.questoes[0]["materia"] == "DevOps e Entrega de Software"
    assert sim.lacunas == {"DevOps e Entrega de Software": 1}


def test_vinculo_vale_so_para_o_cargo_e_autoral_completa(con):
    db.salvar_questao(con, _real(1, "Informática"))
    ligada = con.execute("SELECT id FROM questoes WHERE id_qc='R1'").fetchone()["id"]
    materia = "Bancos de Dados NoSQL"
    db.vincular_questao(con, ligada, "dpdf", CARGO, materia)
    db.salvar_autoral(con, _autoral(1))

    outro = por_edital.montar(con, {materia: 1}, cargo="Outro cargo", concurso_vinculos="dpdf")
    assert outro.questoes == []

    sim = por_edital.montar(
        con, {materia: 2}, cargo=CARGO, concurso_vinculos="dpdf", incluir_autorais=True
    )
    assert [q["fonte"] for q in sim.questoes] == ["pci", "autoral"]
    assert sim.lacunas == {}


def test_vinculo_prefere_o_numero_de_alternativas_do_edital(con):
    cinco = {"A": "a", "B": "b", "C": "c", "D": "d", "E": "e"}
    db.salvar_questao(con, _real(1, "Informática"))
    db.salvar_questao(con, _real(2, "Informática", alternativas=cinco))
    for linha in con.execute("SELECT id FROM questoes").fetchall():
        db.vincular_questao(con, linha["id"], "dpdf", CARGO, "Materia")
    primeira = db.sortear_vinculadas(con, "dpdf", CARGO, "Materia", 1, opcoes=5)[0]
    assert primeira["id_qc"] == "R2"
    assert len(db.sortear_vinculadas(con, "dpdf", CARGO, "Materia", 2, opcoes=5)) == 2


def _cliente_edital(tmp_path, monkeypatch, materias_edital):
    import edital_loader
    import web_api

    monkeypatch.setattr(web_api, "PASTA_SIMULADOS", tmp_path)
    monkeypatch.setattr(edital_loader, "listar_cargos", lambda c: [CARGO])
    monkeypatch.setattr(edital_loader, "obter_pesos", lambda c, g: materias_edital)
    monkeypatch.setattr(edital_loader, "carregar_edital", lambda c: {"formato": "Multipla_Escolha"})
    return TestClient(web_api.app)


def test_caixa_de_materias_limita_o_simulado_e_a_quantidade_se_divide(con, tmp_path, monkeypatch):
    for n in range(10):
        db.salvar_questao(con, _real(f"P{n}", "Língua Portuguesa"))
        db.salvar_questao(con, _real(f"M{n}", "Matemática"))
    cliente = _cliente_edital(tmp_path, monkeypatch, {"Língua Portuguesa": 5, "Matemática": 5})
    corpo = {"concurso": "dpdf", "cargo": CARGO, "formato": "multipla_escolha", "quantidade": 8}

    so_portugues = cliente.post(
        "/api/v2/simulado/gerar", json={**corpo, "materias": ["Língua Portuguesa"]}
    )
    assert so_portugues.status_code == 200
    # As 8 são todas de Português, não só a fatia dela na prova.
    assert so_portugues.json()["questoes_geradas"] == 8
    assert so_portugues.json()["arquivo"].endswith("8q_1materias.pdf")


def test_caixa_de_materias_sem_nenhuma_marcada_da_erro(con, tmp_path, monkeypatch):
    cliente = _cliente_edital(tmp_path, monkeypatch, {"Língua Portuguesa": 5})
    r = cliente.post(
        "/api/v2/simulado/gerar",
        json={"concurso": "dpdf", "cargo": CARGO, "quantidade": 8, "materias": []},
    )
    assert r.status_code == 400


def test_treino_com_nome_do_edital_acha_questao_guardada_com_outro_nome(con, tmp_path, monkeypatch):
    """O botão de treino de "Conhecimentos do Cargo (TI)" devolvia 404."""
    db.salvar_questao(con, _real(1, "Informática"))
    ligada = con.execute("SELECT id FROM questoes").fetchone()["id"]
    db.vincular_questao(con, ligada, "dpdf", CARGO, "Conhecimentos do Cargo (TI)")
    cliente = _cliente_edital(tmp_path, monkeypatch, {"Conhecimentos do Cargo (TI)": 10})

    r = cliente.post(
        "/api/v2/simulado/gerar",
        json={
            "modo": "materia",
            "materia": "Conhecimentos do Cargo (TI)",
            "concurso": "dpdf",
            "cargo": CARGO,
            "quantidade": 1,
            "formato": "multipla_escolha",
        },
    )
    assert r.status_code == 200
    assert r.json()["questoes_geradas"] == 1


def test_quantidade_por_materia_e_exata_e_zero_fica_de_fora(con, tmp_path, monkeypatch):
    for n in range(10):
        db.salvar_questao(con, _real(f"P{n}", "Língua Portuguesa"))
        db.salvar_questao(con, _real(f"M{n}", "Matemática"))
    cliente = _cliente_edital(tmp_path, monkeypatch, {"Língua Portuguesa": 5, "Matemática": 5})
    r = cliente.post(
        "/api/v2/simulado/gerar",
        json={
            "concurso": "dpdf",
            "cargo": CARGO,
            "formato": "multipla_escolha",
            "quantidades": {"Língua Portuguesa": 7, "Matemática": 0, "Inventada": 3},
        },
    )
    assert r.status_code == 200
    assert r.json()["questoes_geradas"] == 7
    assert "7q" in r.json()["arquivo"]


def test_quantidades_todas_zeradas_da_erro(con, tmp_path, monkeypatch):
    cliente = _cliente_edital(tmp_path, monkeypatch, {"Língua Portuguesa": 5})
    r = cliente.post(
        "/api/v2/simulado/gerar",
        json={"concurso": "dpdf", "cargo": CARGO, "quantidades": {"Língua Portuguesa": 0}},
    )
    assert r.status_code == 400


def test_disponibilidade_bate_com_o_que_o_simulado_traz(con, tmp_path, monkeypatch):
    db.salvar_questao(con, _real(1, "Língua Portuguesa"))
    db.salvar_questao(con, _real(2, "Língua Portuguesa", gabarito=""))
    db.salvar_questao(con, _real(3, "Informática"))
    ligada = con.execute("SELECT id FROM questoes WHERE id_qc='R3'").fetchone()["id"]
    db.vincular_questao(con, ligada, "dpdf", CARGO, "Bancos de Dados NoSQL")
    db.salvar_autoral(con, _autoral(1))
    pesos = {"Língua Portuguesa": 5, "Bancos de Dados NoSQL": 5, "Legislação Específica": 5}
    selecao = {"Legislação Específica": {"sem_acervo": True}}

    d = por_edital.disponibilidade(con, pesos, cargo=CARGO, selecao=selecao, concurso_vinculos="dpdf")

    assert d["Língua Portuguesa"] == {"reais": 2, "com_gabarito": 1, "autorais": 0}
    assert d["Bancos de Dados NoSQL"] == {"reais": 1, "com_gabarito": 1, "autorais": 1}
    assert d["Legislação Específica"] == {"reais": 0, "com_gabarito": 0, "autorais": 0}


def test_excluir_simulado_apaga_so_o_pdf_pedido(tmp_path, monkeypatch):
    import web_api

    pasta = tmp_path / "gerados"
    (pasta / "dpdf").mkdir(parents=True)
    alvo = pasta / "dpdf" / "a.pdf"
    outro = pasta / "dpdf" / "b.pdf"
    alvo.write_bytes(b"%PDF")
    outro.write_bytes(b"%PDF")
    monkeypatch.setattr(web_api, "PASTA_SIMULADOS", pasta)
    cliente = TestClient(web_api.app)

    # "*.pdf" é nome, não padrão: não pode apagar o primeiro arquivo que encontrar.
    assert cliente.delete("/api/simulados/*.pdf").status_code == 404
    assert alvo.exists() and outro.exists()

    assert cliente.delete("/api/simulados/a.pdf").status_code == 200
    assert not alvo.exists() and outro.exists()
    assert cliente.delete("/api/simulados/a.pdf").status_code == 404


def test_download_nao_serve_arquivo_do_projeto(tmp_path, monkeypatch):
    import web_api

    monkeypatch.setattr(web_api, "PASTA_SIMULADOS", tmp_path)
    cliente = TestClient(web_api.app)
    assert cliente.get("/api/simulados/download/config.py").status_code == 400
    assert cliente.delete("/api/simulados/config.py").status_code == 400
