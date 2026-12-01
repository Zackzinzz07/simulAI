"""Testes unitários para o parser da Consulplan e Instituto ACCESS.

Testa funções puras de parsing, sanitização, detecção de ruídos e classificação.
"""

from pathlib import Path
import pytest

from scrapers.consulplan import parser


def test_limpo_ligaduras_e_lixo():
    # Ligadura unicode \ufb01
    bruto = "A con\ufb01gura\u00e7\u00e3o do servidor \ufb01cou correta. \u0099"
    esperado = "A configuração do servidor ficou correta."
    assert parser.limpo(bruto) == esperado

    # Hífen de rodapé de página
    com_rodape = "Questão sobre redes de computadores. - 12 -"
    assert parser.limpo(com_rodape) == "Questão sobre redes de computadores."


def test_incompleta():
    # Referência a código anterior
    en_incompleto = "Considerando o comando sql anterior, assinale a alternativa correta."
    assert parser.incompleta(en_incompleto) is True

    # Anexo ausente no final do enunciado
    en_anexo_fim = "Observe o código a seguir:\n"
    assert parser.incompleta(en_anexo_fim) is True

    # Enunciado autossuficiente completo
    en_completo = (
        "No contexto do protocolo TCP/IP, qual porta padrão é utilizada pelo serviço SSH para "
        "comunicação segura em redes de computadores?"
    )
    assert parser.incompleta(en_completo) is False


def test_contaminada():
    # Cabeçalho vazado no enunciado
    en_sujo = "CONCURSO PÚBLICO - MINISTÉRIO PÚBLICO DO ESTADO DE SERVIDOR DO CARGO"
    alts_normais = {"A": "Opção A", "B": "Opção B", "C": "Opção C", "D": "Opção D"}
    assert parser.contaminada(en_sujo, alts_normais) is True

    # Opção desproporcional com vazamento de texto
    alts_contaminadas = {
        "A": "Curta",
        "B": "Curta",
        "C": "Curta",
        "D": "Texto gigante " * 30,  # > 240 chars e > 6x mediana
    }
    assert parser.contaminada("Enunciado normal", alts_contaminadas) is True

    # Questão limpa
    assert parser.contaminada("Enunciado normal", alts_normais) is False


def test_secao_padrao():
    assert parser.secao_padrao("LÍNGUA PORTUGUESA") == "portugues"
    assert parser.secao_padrao("RACIOCÍNIO LÓGICO-MATEMÁTICO") == "logica"
    assert parser.secao_padrao("NOÇÕES DE INFORMÁTICA") == "informatica_basica"
    assert parser.secao_padrao("CONHECIMENTOS ESPECÍFICOS") == "especifico"
    assert parser.secao_padrao("DIREITO CONSTITUCIONAL") == "legislacao"
    assert parser.secao_padrao("TÍTULO INVENTADO") is None


def test_classificar_cristalina():
    # Banco de Dados
    en_db = "Em um banco de dados relacional, uma chave primária garante unicidade das tuplas em uma tabela SGBD PostgreSQL."
    alts_db = {"A": "SELECT FROM", "B": "INNER JOIN", "C": "DELETE", "D": "DROP"}
    topico, score = parser.classificar_cristalina(en_db, alts_db)
    assert topico == "3. Bancos de dados"
    assert parser.TOPICO_SLUGS[topico] == "banco-de-dados"
    assert score >= 2

    # Redes de Computadores
    en_redes = "Na pilha TCP/IP, o protocolo DHCP e o protocolo DNS atuam na camada de aplicação para roteamento."
    alts_redes = {"A": "VLAN", "B": "Switch", "C": "Sub-rede CIDR", "D": "BGP"}
    topico, score = parser.classificar_cristalina(en_redes, alts_redes)
    assert topico == "5. Servidores web e redes de computadores"
    assert parser.TOPICO_SLUGS[topico] == "redes-de-computadores"

    # Segurança da Informação
    en_seg = "Um ataque de negação de serviço DDoS explora vulnerabilidades com malware ransomware e criptografia RSA."
    alts_seg = {"A": "Firewall", "B": "IDS", "C": "Hash SHA-256", "D": "Certificado digital"}
    topico, score = parser.classificar_cristalina(en_seg, alts_seg)
    assert topico == "7. Segurança da informação, backup e certificação digital"
    assert parser.TOPICO_SLUGS[topico] == "seguranca-da-informacao"

    # Nuvem / DevOps
    en_nuvem = "Na computação em nuvem, contêineres Docker orquestrados por Kubernetes permitem integração contínua CI/CD."
    alts_nuvem = {"A": "AWS S3", "B": "Terraform", "C": "Ansible", "D": "IaaS"}
    topico, score = parser.classificar_cristalina(en_nuvem, alts_nuvem)
    assert topico == "8. Computação em nuvem e DevOps"
    assert parser.TOPICO_SLUGS[topico] == "computacao-em-nuvem"

    # Fora TI (ex: Scrum, UML, Excel)
    en_fora = "No framework Scrum, o Product Owner prioriza o backlog da sprint conforme os diagramas de classes da UML."
    alts_fora = {"A": "Kanban", "B": "Sprint", "C": "Daily", "D": "Review"}
    topico, _ = parser.classificar_cristalina(en_fora, alts_fora)
    assert topico is None

    # Fora Lei (ex: Lei Orgânica, licitações)
    en_lei = "De acordo com a Lei Complementar municipal e o estatuto dos servidores públicos, o processo administrativo..."
    alts_lei = {"A": "Improbidade", "B": "Advertência", "C": "Demissão", "D": "Suspensão"}
    topico, _ = parser.classificar_cristalina(en_lei, alts_lei)
    assert topico is None


def test_casar_secoes():
    secoes = [
        {"cargo": "ANALISTA DE SISTEMAS", "tipo": 1, "respostas": {1: "A", 2: "B"}},
        {"cargo": "TÉCNICO EM INFORMÁTICA", "tipo": 1, "respostas": {1: "C", 2: "D"}},
        {"cargo": "TÉCNICO EM INFORMÁTICA", "tipo": 2, "respostas": {1: "B", 2: "A"}},
    ]
    txt_prova = (
        "CONCURSO PÚBLICO\n"
        "TIPO 1 - BRANCA\n"
        "CARGO: TÉCNICO EM INFORMÁTICA\n"
        "QUESTÃO 1\n"
    )
    slug = "consulplan-2022-tecnico-em-informatica"
    melhor, nota, tipo, alvo = parser.casar(txt_prova, slug, secoes)
    assert melhor is not None
    assert melhor["cargo"] == "TÉCNICO EM INFORMÁTICA"
    assert melhor["tipo"] == 1
    assert tipo == 1
    assert nota >= 0.99


def test_texto_base_so_atribui_quando_as_citacoes_batem():
    from scrapers.consulplan import texto_base

    texto = "Primeiro parágrafo com a frase que será citada aqui mesmo.\nSegundo parágrafo."
    alts = {"A": "a", "B": "b", "C": "c", "D": "d"}
    certa = {"numero": 1, "secao": "portugues", "enunciado": "No trecho “a frase que será citada” (2º§), há?", "alternativas": alts}
    errada = {"numero": 2, "secao": "portugues", "enunciado": "No trecho “uma frase de outro texto qualquer”, há?", "alternativas": alts}
    depois = {"numero": 3, "secao": "portugues", "enunciado": "Segundo o texto, é correto?", "alternativas": alts}

    atribuidas = texto_base.atribuir(texto, [certa, errada, depois])
    # A citação que não bate indica outro texto, então as seguintes também ficam sem.
    assert atribuidas == {1: texto}


def test_texto_base_recusa_paragrafo_que_nao_existe():
    from scrapers.consulplan import texto_base

    assert not texto_base.texto_serve("Um.\nDois.", "No (5º§), há?", {"A": "a"})
    assert texto_base.texto_serve("Um.\nDois.", "No (2º§), há?", {"A": "a"})


def test_importador_le_ano_com_sublinhado_no_slug():
    from scripts import importar_provas_pdf

    assert importar_provas_pdf.extrair_ano("ufac_2025_analista_ti") == 2025
    assert importar_provas_pdf.extrair_ano("consulplan-2017-tre-rj") == 2017


def test_secao_desconhecida_nao_vira_informatica():
    from scripts import importar_provas_pdf

    q = {"secao": None, "secao_titulo": None, "enunciado": "Acerca do texto, é incorreto?", "alternativas": {"A": "a"}}
    assert importar_provas_pdf.resolver_materia_questao(q, [])[0] is None
