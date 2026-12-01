"""Testes do validador das skills (skills/validar.py). Não usam banco de dados."""

import copy
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from skills.validar import (
    Resultado,
    formatar,
    ler_chave,
    main,
    validar_auditoria,
    validar_classificacao,
    validar_geracao,
    validar_transcricao,
)

RAIZ = Path(__file__).resolve().parent.parent


def _contem(mensagens: list[str], trecho: str) -> bool:
    return any(trecho in m for m in mensagens)


# ---------------------------------------------------------------------------
# Transcrição
# ---------------------------------------------------------------------------


def _questao_transcrita(
    numero: int = 1, gabarito: str | None = "B", **extra: Any
) -> dict[str, Any]:
    questao: dict[str, Any] = {
        "numero": numero,
        "secao": "Língua Portuguesa",
        "texto_base": None,
        "enunciado": "Assinale a alternativa correta.",
        "alternativas": {"A": "um", "B": "dois", "C": "três", "D": "quatro", "E": "cinco"},
        "gabarito": gabarito,
        "anulada": False,
        "depende_figura": False,
        "figura": None,
        "conteudo": None,
        "tipo_caderno": "Tipo 1 - Branco",
    }
    questao.update(extra)
    return questao


def test_transcricao_valida():
    res = validar_transcricao([_questao_transcrita(1), _questao_transcrita(2, "E")])
    assert res.ok and not res.avisos


def test_transcricao_valida_com_quatro_alternativas_e_anulada():
    q = _questao_transcrita(
        3,
        None,
        anulada=True,
        alternativas={"A": "a", "B": "b", "C": "c", "D": "d"},
    )
    assert validar_transcricao([q]).ok


def test_transcricao_nao_e_lista():
    res = validar_transcricao({"numero": 1})
    assert not res.ok and _contem(res.erros, "lista")


def test_transcricao_elemento_nao_objeto():
    assert _contem(validar_transcricao(["x"]).erros, "objeto")


@pytest.mark.parametrize(
    "campo", ["numero", "secao", "enunciado", "alternativas", "gabarito", "anulada", "tipo_caderno"]
)
def test_transcricao_campo_obrigatorio_ausente(campo: str):
    q = _questao_transcrita()
    del q[campo]
    res = validar_transcricao([q])
    assert not res.ok and _contem(res.erros, campo)


def test_transcricao_tipos_errados():
    q = _questao_transcrita(numero="1", anulada="nao", depende_figura=1)
    erros = validar_transcricao([q]).erros
    assert _contem(erros, "'numero'") and _contem(erros, "'anulada'")
    assert _contem(erros, "'depende_figura'")


def test_transcricao_numero_bool_nao_vale_como_inteiro():
    assert not validar_transcricao([_questao_transcrita(numero=True)]).ok


@pytest.mark.parametrize(
    "alternativas",
    [
        {"A": "a", "B": "b", "C": "c"},
        {"A": "a", "B": "b", "D": "d", "E": "e"},
        {"a": "a", "b": "b", "c": "c", "d": "d"},
        {"A": "a", "B": "b", "C": "c", "D": "d", "E": "e", "F": "f"},
        {"B": "b", "C": "c", "D": "d", "E": "e"},
    ],
)
def test_transcricao_letras_invalidas(alternativas: dict[str, str]):
    res = validar_transcricao([_questao_transcrita(alternativas=alternativas)])
    assert _contem(res.erros, "consecutivas")


def test_transcricao_alternativa_vazia():
    q = _questao_transcrita(alternativas={"A": "a", "B": "  ", "C": "c", "D": "d"}, gabarito="A")
    assert _contem(validar_transcricao([q]).erros, "sem texto")


def test_transcricao_gabarito_fora_das_alternativas():
    q = _questao_transcrita(alternativas={"A": "a", "B": "b", "C": "c", "D": "d"}, gabarito="E")
    assert _contem(validar_transcricao([q]).erros, "não está entre as alternativas")


def test_transcricao_gabarito_null_sem_anulada():
    assert _contem(validar_transcricao([_questao_transcrita(gabarito=None)]).erros, "anulada")


def test_transcricao_anulada_com_gabarito():
    q = _questao_transcrita(anulada=True)
    assert _contem(validar_transcricao([q]).erros, "anulada deve ter gabarito null")


def test_transcricao_numero_repetido():
    res = validar_transcricao([_questao_transcrita(1), _questao_transcrita(1)])
    assert _contem(res.erros, "repetido")


def test_transcricao_avisos():
    q = _questao_transcrita(
        enunciado="12. Qual é a [ILEGÍVEL] correta?", depende_figura=True, figura=None
    )
    avisos = validar_transcricao([q]).avisos
    assert _contem(avisos, "número da questão")
    assert _contem(avisos, "ILEGÍVEL")
    assert _contem(avisos, "figura")


def test_transcricao_aviso_cadernos_misturados():
    q2 = _questao_transcrita(2, tipo_caderno="Tipo 2 - Verde")
    assert _contem(validar_transcricao([_questao_transcrita(1), q2]).avisos, "tipo_caderno")


# --- chave oficial ---


def test_ler_chave():
    chave = ler_chave("# tipo 1\n1 A\n2 b\n\n3 *  # anulada\n")
    assert chave == {1: "A", 2: "B", 3: None}


@pytest.mark.parametrize("texto", ["1", "um A", "1 F", "1 A B", "1 A\n1 B"])
def test_ler_chave_invalida(texto: str):
    with pytest.raises(ValueError):
        ler_chave(texto)


def test_chave_confere():
    res = validar_transcricao(
        [_questao_transcrita(1, "B"), _questao_transcrita(2, None, anulada=True)],
        {1: "B", 2: None},
    )
    assert res.ok and not res.avisos


def test_chave_lista_divergencias():
    questoes = [_questao_transcrita(n, "B") for n in (1, 2, 3)]
    res = validar_transcricao(questoes, {1: "B", 2: "C", 3: None})
    assert len(res.erros) == 2
    assert _contem(res.erros, "item 2 (numero 2): gabarito 'B' diverge da chave oficial (C)")
    assert _contem(res.erros, "ANULADA")


def test_chave_anulada_na_transcricao_mas_nao_na_chave():
    q = _questao_transcrita(1, None, anulada=True)
    assert _contem(validar_transcricao([q], {1: "A"}).erros, "chave oficial tem A")


def test_chave_avisa_questao_ausente_dos_dois_lados():
    res = validar_transcricao([_questao_transcrita(1, "A")], {1: "A", 2: "B"})
    assert res.ok and _contem(res.avisos, "questão 2 da chave")
    res = validar_transcricao([_questao_transcrita(5, "A")], {1: "A"})
    assert _contem(res.avisos, "sem entrada na chave")


# ---------------------------------------------------------------------------
# Auditoria
# ---------------------------------------------------------------------------


def _achado(identificador: Any = 10, **extra: Any) -> dict[str, Any]:
    achado: dict[str, Any] = {
        "id": identificador,
        "problema": "gabarito_errado",
        "conteudo_sugerido": None,
        "gabarito_sugerido": "C",
        "justificativa": "Resolvendo passo a passo, o resultado é 12, que está na alternativa C.",
    }
    achado.update(extra)
    return achado


def test_auditoria_valida_e_lista_vazia():
    assert validar_auditoria([_achado(1), _achado("q-2")]).ok
    assert validar_auditoria([]).ok


def test_auditoria_nao_e_lista():
    assert not validar_auditoria({"id": 1}).ok


@pytest.mark.parametrize(
    "campo", ["id", "problema", "conteudo_sugerido", "gabarito_sugerido", "justificativa"]
)
def test_auditoria_campo_ausente(campo: str):
    a = _achado()
    del a[campo]
    assert not validar_auditoria([a]).ok


def test_auditoria_problema_fora_do_enum():
    res = validar_auditoria([_achado(problema="errada")])
    assert _contem(res.erros, "'problema'")


@pytest.mark.parametrize(
    "problema",
    [
        "fora_da_materia",
        "fora_do_conteudo",
        "conteudo_errado",
        "gabarito_errado",
        "incompleta",
        "outro_idioma",
        "desatualizada",
    ],
)
def test_auditoria_aceita_cada_problema(problema: str):
    a = _achado(problema=problema, gabarito_sugerido=None, conteudo_sugerido="Item do edital")
    assert validar_auditoria([a]).ok


def test_auditoria_gabarito_sugerido_invalido():
    assert not validar_auditoria([_achado(gabarito_sugerido="F")]).ok


def test_auditoria_id_invalido_e_repetido():
    assert _contem(validar_auditoria([_achado(True)]).erros, "'id'")
    assert _contem(validar_auditoria([_achado(1), _achado(1)]).erros, "repetido")


def test_auditoria_justificativa_vazia_e_longa():
    assert not validar_auditoria([_achado(justificativa=" ")]).ok
    longa = _achado(justificativa=" ".join(["palavra"] * 26))
    res = validar_auditoria([longa])
    assert res.ok and _contem(res.avisos, "25 palavras")


def test_auditoria_avisos_de_coerencia():
    assert _contem(validar_auditoria([_achado(gabarito_sugerido=None)]).avisos, "gabarito_sugerido")
    outro = _achado(problema="incompleta", gabarito_sugerido="A")
    assert _contem(validar_auditoria([outro]).avisos, "só faz sentido")
    sem_conteudo = _achado(problema="conteudo_errado", gabarito_sugerido=None)
    assert _contem(validar_auditoria([sem_conteudo]).avisos, "conteudo_sugerido")


# ---------------------------------------------------------------------------
# Classificação
# ---------------------------------------------------------------------------


def _classificada(identificador: Any = 1, **extra: Any) -> dict[str, Any]:
    item: dict[str, Any] = {
        "id": identificador,
        "conteudo": "Estabelecimento agropecuário",
        "nivel": 2,
        "justificativa_nivel": {
            "conceitos": "nível 2: um conceito",
            "pedido": "nível 2: aplicar a casos",
            "passos": "nível 2: dois passos",
            "formato": "nível 2: 'assinale a única'",
            "alternativas": "nível 2: parecidas com a certa",
        },
    }
    item.update(extra)
    return item


def test_classificacao_valida():
    assert validar_classificacao([_classificada(1), _classificada(2, nivel=3)]).ok


def test_classificacao_nao_e_lista():
    assert not validar_classificacao("x").ok


@pytest.mark.parametrize("nivel", [0, 4, "2", 2.5, True, None])
def test_classificacao_nivel_invalido(nivel: Any):
    res = validar_classificacao([_classificada(nivel=nivel)])
    assert not res.ok and _contem(res.erros, "'nivel'")


@pytest.mark.parametrize("campo", ["id", "conteudo", "nivel", "justificativa_nivel"])
def test_classificacao_campo_ausente(campo: str):
    item = _classificada()
    del item[campo]
    assert not validar_classificacao([item]).ok


@pytest.mark.parametrize("criterio", ["conceitos", "pedido", "passos", "formato", "alternativas"])
def test_classificacao_criterio_ausente_ou_vazio(criterio: str):
    item = _classificada()
    del item["justificativa_nivel"][criterio]
    assert _contem(validar_classificacao([item]).erros, criterio)
    item = _classificada()
    item["justificativa_nivel"][criterio] = ""
    assert _contem(validar_classificacao([item]).erros, criterio)


def test_classificacao_conteudo_null_e_extras_so_avisam():
    item = _classificada(conteudo=None)
    item["justificativa_nivel"]["outro"] = "x"
    res = validar_classificacao([item])
    assert res.ok and len(res.avisos) == 2


def test_classificacao_id_repetido():
    assert _contem(validar_classificacao([_classificada(1), _classificada(1)]).erros, "repetido")


# ---------------------------------------------------------------------------
# Geração
# ---------------------------------------------------------------------------

_LETRAS = "ABCDE"


def _gerada(gabarito: str = "B", **extra: Any) -> dict[str, Any]:
    alternativas = {
        "A": "industrial, pela transformação de insumos",
        "B": "pecuária, pela criação de animais em geral",
        "C": "extrativista, pela coleta de produtos nativos",
        "D": "aquícola, pela criação de organismos aquáticos",
        "E": "comercial, pela compra e venda de produtos",
    }
    item: dict[str, Any] = {
        "conteudo": "Atividades do estabelecimento",
        "banca": "Cesgranrio",
        "nivel_alvo": 1,
        "enunciado": "A criação de animais para produção de carne ou leite é atividade:",
        "alternativas": alternativas,
        "gabarito": gabarito,
        "prova_do_gabarito": {"trecho": "trecho literal da apostila", "onde": "cap. 2, p. 14"},
        "confusoes": {letra: f"confusão com {letra}" for letra in _LETRAS if letra != gabarito},
        "origem": "gerada_ia",
        "modelo": "modelo-x",
    }
    item.update(extra)
    return item


def _lote(n: int) -> list[dict[str, Any]]:
    """Lote bom: gabaritos rotacionados e certa nunca a mais longa."""
    lote = []
    for i in range(n):
        item = _gerada(_LETRAS[i % 5])
        lote.append(item)
    return lote


def test_geracao_valida():
    res = validar_geracao(_lote(10))
    assert res.ok and not res.avisos


def test_geracao_nao_e_lista():
    assert not validar_geracao({}).ok


@pytest.mark.parametrize(
    "campo",
    [
        "conteudo",
        "banca",
        "nivel_alvo",
        "enunciado",
        "alternativas",
        "gabarito",
        "prova_do_gabarito",
        "confusoes",
        "origem",
        "modelo",
    ],
)
def test_geracao_campo_ausente(campo: str):
    item = _gerada()
    del item[campo]
    assert not validar_geracao([item]).ok


def test_geracao_banca_vazia():
    assert _contem(validar_geracao([_gerada(banca="  ")]).erros, "banca")


def test_geracao_trecho_vazio():
    item = _gerada(prova_do_gabarito={"trecho": "  ", "onde": "p. 1"})
    assert _contem(validar_geracao([item]).erros, "trecho")
    item = _gerada(prova_do_gabarito={"onde": "p. 1"})
    assert _contem(validar_geracao([item]).erros, "trecho")


def test_geracao_origem_e_nivel():
    assert _contem(validar_geracao([_gerada(origem="real")]).erros, "gerada_ia")
    assert _contem(validar_geracao([_gerada(nivel_alvo=4)]).erros, "nivel_alvo")


def test_geracao_alternativas_e_gabarito_invalidos():
    item = _gerada(alternativas={"A": "a", "B": "b", "C": "c"})
    assert _contem(validar_geracao([item]).erros, "consecutivas")
    assert _contem(validar_geracao([_gerada(gabarito="F")]).erros, "não está entre")
    item = _gerada()
    item["alternativas"]["C"] = ""
    assert _contem(validar_geracao([item]).erros, "sem texto")


@pytest.mark.parametrize(
    "frase",
    [
        "Todas as anteriores",
        "nenhuma das anteriores",
        "Todas as alternativas anteriores",
        "NENHUMA DAS ANTERIORES",
    ],
)
def test_geracao_proibe_todas_ou_nenhuma_das_anteriores(frase: str):
    item = _gerada()
    item["alternativas"]["E"] = frase
    assert _contem(validar_geracao([item]).erros, "anteriores")


def test_geracao_alternativas_identicas():
    item = _gerada()
    item["alternativas"]["D"] = item["alternativas"]["C"]
    assert _contem(validar_geracao([item]).erros, "idêntico")


def test_geracao_confusoes():
    item = _gerada()
    item["confusoes"]["B"] = "não devia existir"
    assert _contem(validar_geracao([item]).erros, "letra do gabarito")
    item = _gerada()
    item["confusoes"]["Z"] = "x"
    assert _contem(validar_geracao([item]).erros, "não são alternativas")
    item = _gerada()
    del item["confusoes"]["A"]
    res = validar_geracao([item])
    assert res.ok and _contem(res.avisos, "sem confusão anotada")


def test_geracao_aviso_razao_de_tamanho():
    item = _gerada()
    item["alternativas"]["A"] = "curta"
    item["alternativas"]["B"] = "uma alternativa muito mais longa do que a menor de todas as demais"
    res = validar_geracao([item])
    assert res.ok and _contem(res.avisos, "x o tamanho da menor")


def test_geracao_aviso_razao_exatamente_no_limite_nao_avisa():
    item = _gerada()
    for letra in "ABCDE":
        item["alternativas"][letra] = "x" * 10
    item["alternativas"]["B"] = "x" * 25
    assert not validar_geracao([item]).avisos


def test_geracao_aviso_certa_mais_longa_no_lote():
    lote = []
    for i in range(5):
        item = _gerada("ABCDE"[i])
        for letra in "ABCDE":
            item["alternativas"][letra] = f"texto curto {letra}"
        item["alternativas"][item["gabarito"]] = "texto curto, mas a certa é maior"
        lote.append(item)
    res = validar_geracao(lote)
    assert res.ok and _contem(res.avisos, "a mais longa em 5 de 5")


def test_geracao_certa_mais_longa_nao_avisa_em_lote_pequeno():
    item = _gerada("A")
    item["alternativas"]["A"] = "texto curto, mas a certa é maior"
    for letra in "BCDE":
        item["alternativas"][letra] = f"texto curto {letra}"
    assert not _contem(validar_geracao([item]).avisos, "a mais longa")


def test_geracao_aviso_letra_dominante_em_lote_de_dez():
    lote = [_gerada("B") for _ in range(10)]
    avisos = validar_geracao(lote).avisos
    assert _contem(avisos, "a letra B é o gabarito de 10 de 10")


def test_geracao_letra_dominante_nao_avisa_em_lote_pequeno_nem_no_limite():
    assert not _contem(validar_geracao([_gerada("B") for _ in range(9)]).avisos, "letra B")
    no_limite = [_gerada(letra) for letra in "AAAABBCCDE"]  # A = 40%, não passa de 40%
    assert not _contem(validar_geracao(no_limite).avisos, "letra A")
    acima = [_gerada(letra) for letra in "AAAAABBCCD"]  # A = 50%
    assert _contem(validar_geracao(acima).avisos, "letra A")


# ---------------------------------------------------------------------------
# Saída e CLI
# ---------------------------------------------------------------------------


def test_formatar():
    res = Resultado(erros=["a"], avisos=["b"])
    texto = formatar(res, "x.json")
    assert "ERRO: a" in texto and "AVISO: b" in texto
    assert texto.endswith("x.json: 1 erro(s), 1 aviso(s). REPROVADO")
    assert formatar(Resultado(), "y.json").endswith("OK")


def _gravar(caminho: Path, dados: Any) -> Path:
    caminho.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return caminho


def test_cli_valido_retorna_zero(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    arquivo = _gravar(tmp_path / "t.json", [_questao_transcrita()])
    assert main(["transcricao", str(arquivo)]) == 0
    assert "OK" in capsys.readouterr().out


def test_cli_erro_retorna_um(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    arquivo = _gravar(tmp_path / "c.json", [_classificada(nivel=9)])
    assert main(["classificacao", str(arquivo)]) == 1
    assert "REPROVADO" in capsys.readouterr().out


def test_cli_aviso_nao_reprova(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    arquivo = _gravar(tmp_path / "g.json", [_gerada("B") for _ in range(10)])
    assert main(["geracao", str(arquivo)]) == 0
    assert "AVISO" in capsys.readouterr().out


def test_cli_chave(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    arquivo = _gravar(
        tmp_path / "t.json", [_questao_transcrita(1, "B"), _questao_transcrita(2, "B")]
    )
    chave = tmp_path / "chave.txt"
    chave.write_text("1 B\n2 C\n", encoding="utf-8")
    assert main(["transcricao", str(arquivo), "--chave", str(chave)]) == 1
    assert "diverge da chave oficial (C)" in capsys.readouterr().out
    chave.write_text("1 B\n2 B\n", encoding="utf-8")
    assert main(["transcricao", str(arquivo), "--chave", str(chave)]) == 0


def test_cli_chave_malformada(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    arquivo = _gravar(tmp_path / "t.json", [_questao_transcrita()])
    chave = tmp_path / "chave.txt"
    chave.write_text("lixo\n", encoding="utf-8")
    assert main(["transcricao", str(arquivo), "--chave", str(chave)]) == 1
    assert "chave inválida" in capsys.readouterr().out


def test_cli_json_invalido_e_arquivo_inexistente(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    ruim = tmp_path / "ruim.json"
    ruim.write_text("{nao é json", encoding="utf-8")
    assert main(["auditoria", str(ruim)]) == 1
    assert "não é JSON válido" in capsys.readouterr().out
    assert main(["auditoria", str(tmp_path / "nao_existe.json")]) == 1
    assert "não consegui ler" in capsys.readouterr().out


def test_cli_json_que_nao_e_lista(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    arquivo = _gravar(tmp_path / "x.json", {"id": 1})
    assert main(["auditoria", str(arquivo)]) == 1
    assert "lista" in capsys.readouterr().out


def test_cli_chave_so_para_transcricao(tmp_path: Path):
    arquivo = _gravar(tmp_path / "a.json", [])
    with pytest.raises(SystemExit) as saida:
        main(["auditoria", str(arquivo), "--chave", str(arquivo)])
    assert saida.value.code == 2


def test_cli_tipo_desconhecido(tmp_path: Path):
    with pytest.raises(SystemExit) as saida:
        main(["outro", str(tmp_path / "a.json")])
    assert saida.value.code == 2


def test_cli_como_modulo(tmp_path: Path):
    arquivo = _gravar(tmp_path / "a.json", [_achado()])
    ok = subprocess.run(
        [sys.executable, "-m", "skills.validar", "auditoria", str(arquivo)],
        cwd=RAIZ,
        capture_output=True,
        text=True,
    )
    assert ok.returncode == 0 and "OK" in ok.stdout
    _gravar(arquivo, [_achado(problema="x")])
    ruim = subprocess.run(
        [sys.executable, "-m", "skills.validar", "auditoria", str(arquivo)],
        cwd=RAIZ,
        capture_output=True,
        text=True,
    )
    assert ruim.returncode == 1


def test_validadores_nao_alteram_a_entrada():
    dados = [_gerada()]
    copia = copy.deepcopy(dados)
    validar_geracao(dados)
    assert dados == copia
