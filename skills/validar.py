"""Validador dos formatos de saída das skills de agente.

Resultado de agente é hipótese até ser verificado. Este módulo faz a parte que um
script consegue verificar: formato, tipos, valores permitidos e, na transcrição,
a conferência do gabarito contra a chave oficial.

Uso:
    python -m skills.validar <tipo> <arquivo.json> [--chave arquivo.txt]

Tipos: transcricao, auditoria, classificacao, geracao.
Código de saída 1 se houver erro. Aviso não reprova.

Camadas: as funções `validar_*`, `ler_chave` e `formatar` são puras (sem I/O).
Só `carregar_json` e `main` leem arquivo ou escrevem na tela.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

LETRAS = "ABCDE"
PROBLEMAS = (
    "fora_da_materia",
    "fora_do_conteudo",
    "conteudo_errado",
    "gabarito_errado",
    "incompleta",
    "outro_idioma",
    "desatualizada",
)
CRITERIOS_NIVEL = ("conceitos", "pedido", "passos", "formato", "alternativas")
NIVEIS = (1, 2, 3)
MAX_PALAVRAS_JUSTIFICATIVA = 25
RAZAO_MAXIMA_TAMANHO = 2.5
PROPORCAO_MAXIMA = 0.40
LOTE_MINIMO_LETRAS = 10
LOTE_MINIMO_MAIS_LONGA = 5

_RE_NUMERO_NO_ENUNCIADO = re.compile(r"^\s*(?:quest[aã]o\s+\d+|\d+\s*[.)\-:])", re.IGNORECASE)
_RE_PROIBIDA = re.compile(r"\b(?:todas|nenhuma)\s+(?:d?as\s+)?(?:alternativas\s+)?anteriores\b")
_RE_LINHA_CHAVE = re.compile(r"^(\d+)\s+([A-Ea-e]|\*)$")


@dataclass
class Resultado:
    """Erros reprovam; avisos só chamam atenção."""

    erros: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.erros

    def erro(self, mensagem: str) -> None:
        self.erros.append(mensagem)

    def aviso(self, mensagem: str) -> None:
        self.avisos.append(mensagem)


Item = tuple[str, dict[str, Any]]


# ---------------------------------------------------------------------------
# Auxiliares de checagem
# ---------------------------------------------------------------------------


def _texto_ok(valor: Any) -> bool:
    return isinstance(valor, str) and bool(valor.strip())


def _int_ok(valor: Any) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool)


def _sem_acento(texto: str) -> str:
    base = unicodedata.normalize("NFD", texto)
    return "".join(c for c in base if unicodedata.category(c) != "Mn")


def _num(valor: float) -> str:
    return f"{valor:.1f}".replace(".", ",")


def _pct(valor: float) -> str:
    return f"{round(valor * 100)}%"


def _itens(dados: Any, res: Resultado, campo_id: str | None) -> list[Item]:
    """Exige lista de objetos. Devolve (rótulo, objeto) de cada elemento válido."""
    if not isinstance(dados, list):
        res.erro("O JSON deve ser uma lista de objetos.")
        return []
    itens: list[Item] = []
    for i, elemento in enumerate(dados):
        rotulo = f"item {i + 1}"
        if not isinstance(elemento, dict):
            res.erro(f"{rotulo}: deve ser um objeto JSON.")
            continue
        if campo_id and isinstance(elemento.get(campo_id), (int, str)):
            rotulo += f" ({campo_id} {elemento[campo_id]})"
        itens.append((rotulo, elemento))
    return itens


def _exigir_texto(
    item: Mapping[str, Any], nome: str, rotulo: str, res: Resultado, *, nulo: bool = False
) -> str | None:
    if nome not in item:
        res.erro(f"{rotulo}: campo '{nome}' ausente.")
        return None
    valor = item[nome]
    if valor is None and nulo:
        return None
    if not _texto_ok(valor):
        res.erro(f"{rotulo}: '{nome}' deve ser texto não vazio{' ou null' if nulo else ''}.")
        return None
    return str(valor)


def _exigir_int(item: Mapping[str, Any], nome: str, rotulo: str, res: Resultado) -> int | None:
    if nome not in item:
        res.erro(f"{rotulo}: campo '{nome}' ausente.")
        return None
    if not _int_ok(item[nome]):
        res.erro(f"{rotulo}: '{nome}' deve ser número inteiro.")
        return None
    return int(item[nome])


def _exigir_bool(item: Mapping[str, Any], nome: str, rotulo: str, res: Resultado) -> bool | None:
    if nome not in item:
        res.erro(f"{rotulo}: campo '{nome}' ausente.")
        return None
    if not isinstance(item[nome], bool):
        res.erro(f"{rotulo}: '{nome}' deve ser true ou false.")
        return None
    return bool(item[nome])


def _exigir_nivel(item: Mapping[str, Any], nome: str, rotulo: str, res: Resultado) -> None:
    nivel = _exigir_int(item, nome, rotulo, res)
    if nivel is not None and nivel not in NIVEIS:
        res.erro(f"{rotulo}: '{nome}' deve ser 1, 2 ou 3 (veio {nivel}).")


def _validar_alternativas(
    item: Mapping[str, Any], rotulo: str, res: Resultado
) -> dict[str, str] | None:
    """Letras maiúsculas consecutivas (A..D ou A..E), todas com texto."""
    alternativas = item.get("alternativas")
    if not isinstance(alternativas, dict):
        res.erro(f"{rotulo}: 'alternativas' deve ser um objeto {{letra: texto}}.")
        return None
    letras = sorted(str(chave) for chave in alternativas)
    if len(letras) not in (4, 5) or letras != list(LETRAS[: len(letras)]):
        res.erro(
            f"{rotulo}: alternativas devem ser letras maiúsculas consecutivas, "
            f"A..D ou A..E (veio {', '.join(letras) or 'nenhuma'})."
        )
        return None
    vazias = [letra for letra, texto in alternativas.items() if not _texto_ok(texto)]
    if vazias:
        res.erro(f"{rotulo}: alternativa(s) {', '.join(sorted(vazias))} sem texto.")
        return None
    return {str(letra): str(texto) for letra, texto in alternativas.items()}


def _letra_valida(valor: Any, alternativas: Mapping[str, str]) -> bool:
    return isinstance(valor, str) and valor in alternativas


def _exigir_gabarito(
    item: Mapping[str, Any], rotulo: str, alternativas: Mapping[str, str], res: Resultado
) -> None:
    if "gabarito" not in item:
        res.erro(f"{rotulo}: campo 'gabarito' ausente.")
    elif not _letra_valida(item["gabarito"], alternativas):
        res.erro(
            f"{rotulo}: gabarito {item['gabarito']!r} não está entre as alternativas "
            f"({', '.join(sorted(alternativas))})."
        )


# ---------------------------------------------------------------------------
# Transcrição
# ---------------------------------------------------------------------------


def _validar_gabarito_transcricao(
    item: Mapping[str, Any],
    rotulo: str,
    alternativas: Mapping[str, str] | None,
    anulada: bool | None,
    res: Resultado,
) -> None:
    if "gabarito" not in item:
        res.erro(f"{rotulo}: campo 'gabarito' ausente.")
        return
    gabarito = item["gabarito"]
    if gabarito is None:
        if anulada is False:
            res.erro(f"{rotulo}: gabarito null só é permitido em questão anulada.")
        return
    if anulada:
        res.erro(f"{rotulo}: questão anulada deve ter gabarito null (veio {gabarito!r}).")
    elif alternativas is not None and not _letra_valida(gabarito, alternativas):
        res.erro(
            f"{rotulo}: gabarito {gabarito!r} não está entre as alternativas "
            f"({', '.join(sorted(alternativas))})."
        )


def _avisar_textos_transcricao(
    item: Mapping[str, Any], rotulo: str, alternativas: Mapping[str, str] | None, res: Resultado
) -> None:
    enunciado = item.get("enunciado")
    if isinstance(enunciado, str) and _RE_NUMERO_NO_ENUNCIADO.match(enunciado):
        res.aviso(f"{rotulo}: o enunciado parece começar com o número da questão (deve ser sem).")
    textos: list[Any] = [enunciado, item.get("texto_base"), *(alternativas or {}).values()]
    if any(isinstance(t, str) and "[ILEGÍVEL]" in t for t in textos):
        res.aviso(f"{rotulo}: contém [ILEGÍVEL]; conferir no PDF original.")
    if item.get("depende_figura") is True and item.get("figura") is None:
        res.aviso(f"{rotulo}: depende_figura é true, mas 'figura' está null (descreva a figura).")


def _validar_questao_transcrita(rotulo: str, item: Mapping[str, Any], res: Resultado) -> None:
    _exigir_int(item, "numero", rotulo, res)
    _exigir_texto(item, "secao", rotulo, res)
    _exigir_texto(item, "texto_base", rotulo, res, nulo=True)
    _exigir_texto(item, "enunciado", rotulo, res)
    alternativas = _validar_alternativas(item, rotulo, res)
    anulada = _exigir_bool(item, "anulada", rotulo, res)
    _validar_gabarito_transcricao(item, rotulo, alternativas, anulada, res)
    _exigir_bool(item, "depende_figura", rotulo, res)
    _exigir_texto(item, "figura", rotulo, res, nulo=True)
    _exigir_texto(item, "conteudo", rotulo, res, nulo=True)
    _exigir_texto(item, "tipo_caderno", rotulo, res)
    _avisar_textos_transcricao(item, rotulo, alternativas, res)


def _conferir_consistencia_transcricao(itens: Sequence[Item], res: Resultado) -> None:
    vistos: dict[int, str] = {}
    for rotulo, item in itens:
        numero = item.get("numero")
        if not _int_ok(numero):
            continue
        if numero in vistos:
            res.erro(f"{rotulo}: número {numero} repetido (já em {vistos[numero]}).")
        else:
            vistos[numero] = rotulo
    cadernos = {i["tipo_caderno"] for _, i in itens if _texto_ok(i.get("tipo_caderno"))}
    if len(cadernos) > 1:
        res.aviso(
            f"tipo_caderno diferente entre questões ({', '.join(sorted(cadernos))}); "
            "um arquivo deve ter um caderno só."
        )
    tamanhos = {len(i["alternativas"]) for _, i in itens if isinstance(i.get("alternativas"), dict)}
    if len(tamanhos) > 1:
        res.aviso("há questões com 4 e com 5 alternativas no mesmo arquivo; conferir no caderno.")


def ler_chave(texto: str) -> dict[int, str | None]:
    """Lê a chave oficial: linhas 'numero letra', '*' = anulada. '#' comenta."""
    chave: dict[int, str | None] = {}
    for n, bruta in enumerate(texto.splitlines(), start=1):
        linha = bruta.split("#", 1)[0].strip()
        if not linha:
            continue
        achado = _RE_LINHA_CHAVE.match(linha)
        if not achado:
            raise ValueError(
                f"chave, linha {n}: esperado 'numero letra' ou 'numero *', veio {bruta!r}"
            )
        numero = int(achado.group(1))
        valor = None if achado.group(2) == "*" else achado.group(2).upper()
        if numero in chave and chave[numero] != valor:
            raise ValueError(f"chave, linha {n}: questão {numero} aparece com valores diferentes")
        chave[numero] = valor
    return chave


def _conferir_com_chave(
    itens: Sequence[Item], chave: Mapping[int, str | None], res: Resultado
) -> None:
    numeros: set[int] = set()
    for rotulo, item in itens:
        numero = item.get("numero")
        if not _int_ok(numero):
            continue
        numeros.add(numero)
        if numero not in chave:
            res.aviso(f"{rotulo}: questão sem entrada na chave oficial.")
            continue
        oficial, gabarito, anulada = chave[numero], item.get("gabarito"), item.get("anulada")
        if oficial is None and anulada is not True:
            res.erro(
                f"{rotulo}: chave oficial marca ANULADA, transcrição tem gabarito {gabarito!r}."
            )
        elif oficial is not None and anulada is True:
            res.erro(f"{rotulo}: transcrição marca anulada, chave oficial tem {oficial}.")
        elif oficial is not None and gabarito != oficial:
            res.erro(f"{rotulo}: gabarito {gabarito!r} diverge da chave oficial ({oficial}).")
    for numero in sorted(set(chave) - numeros):
        res.aviso(f"questão {numero} da chave oficial não está na transcrição.")


def validar_transcricao(dados: Any, chave: Mapping[int, str | None] | None = None) -> Resultado:
    """Valida a transcrição de um caderno; com `chave`, compara o gabarito por número."""
    res = Resultado()
    itens = _itens(dados, res, "numero")
    for rotulo, item in itens:
        _validar_questao_transcrita(rotulo, item, res)
    _conferir_consistencia_transcricao(itens, res)
    if chave is not None:
        _conferir_com_chave(itens, chave, res)
    return res


# ---------------------------------------------------------------------------
# Auditoria
# ---------------------------------------------------------------------------


def _validar_item_auditoria(rotulo: str, item: Mapping[str, Any], res: Resultado) -> None:
    identificador = item.get("id")
    if (
        "id" not in item
        or isinstance(identificador, bool)
        or not (_int_ok(identificador) or _texto_ok(identificador))
    ):
        res.erro(f"{rotulo}: 'id' deve ser número inteiro ou texto não vazio.")
    problema = item.get("problema")
    if problema not in PROBLEMAS:
        res.erro(f"{rotulo}: 'problema' deve ser um de {', '.join(PROBLEMAS)} (veio {problema!r}).")
    _exigir_texto(item, "conteudo_sugerido", rotulo, res, nulo=True)
    sugerido = item.get("gabarito_sugerido")
    if "gabarito_sugerido" not in item:
        res.erro(f"{rotulo}: campo 'gabarito_sugerido' ausente.")
    elif sugerido is not None and sugerido not in tuple(LETRAS):
        res.erro(f"{rotulo}: 'gabarito_sugerido' deve ser letra A..E ou null (veio {sugerido!r}).")
    justificativa = _exigir_texto(item, "justificativa", rotulo, res)
    if justificativa and len(justificativa.split()) > MAX_PALAVRAS_JUSTIFICATIVA:
        res.aviso(f"{rotulo}: justificativa com mais de {MAX_PALAVRAS_JUSTIFICATIVA} palavras.")
    if problema == "gabarito_errado" and sugerido is None:
        res.aviso(f"{rotulo}: gabarito_errado sem gabarito_sugerido (pista para o revisor).")
    if problema in PROBLEMAS and problema != "gabarito_errado" and sugerido is not None:
        res.aviso(f"{rotulo}: gabarito_sugerido só faz sentido com gabarito_errado.")
    if problema == "conteudo_errado" and item.get("conteudo_sugerido") is None:
        res.aviso(f"{rotulo}: conteudo_errado sem conteudo_sugerido.")


def validar_auditoria(dados: Any) -> Resultado:
    """Valida a lista de questões com problema (lista vazia é válida)."""
    res = Resultado()
    itens = _itens(dados, res, "id")
    vistos: set[str] = set()
    for rotulo, item in itens:
        _validar_item_auditoria(rotulo, item, res)
        identificador = item.get("id")
        if _int_ok(identificador) or _texto_ok(identificador):
            if str(identificador) in vistos:
                res.erro(f"{rotulo}: id {identificador} repetido na lista.")
            vistos.add(str(identificador))
    return res


# ---------------------------------------------------------------------------
# Classificação
# ---------------------------------------------------------------------------


def _validar_justificativa_nivel(rotulo: str, item: Mapping[str, Any], res: Resultado) -> None:
    justificativa = item.get("justificativa_nivel")
    if not isinstance(justificativa, dict):
        res.erro(f"{rotulo}: 'justificativa_nivel' deve ser um objeto com os 5 critérios.")
        return
    for criterio in CRITERIOS_NIVEL:
        if criterio not in justificativa:
            res.erro(f"{rotulo}: justificativa_nivel sem o critério '{criterio}'.")
        elif not _texto_ok(justificativa[criterio]):
            res.erro(f"{rotulo}: justificativa_nivel.{criterio} deve ser texto não vazio.")
    extras = sorted(str(c) for c in justificativa if c not in CRITERIOS_NIVEL)
    if extras:
        res.aviso(
            f"{rotulo}: critérios fora do formato em justificativa_nivel: {', '.join(extras)}."
        )


def validar_classificacao(dados: Any) -> Resultado:
    """Valida a classificação de conteúdo e nível (1 a 3) de cada questão."""
    res = Resultado()
    itens = _itens(dados, res, "id")
    vistos: set[str] = set()
    for rotulo, item in itens:
        identificador = item.get("id")
        if isinstance(identificador, bool) or not (
            _int_ok(identificador) or _texto_ok(identificador)
        ):
            res.erro(f"{rotulo}: 'id' deve ser número inteiro ou texto não vazio.")
        elif str(identificador) in vistos:
            res.erro(f"{rotulo}: id {identificador} repetido na lista.")
        else:
            vistos.add(str(identificador))
        _exigir_texto(item, "conteudo", rotulo, res, nulo=True)
        if "conteudo" in item and item["conteudo"] is None:
            res.aviso(f"{rotulo}: conteudo null (nenhum item do edital corresponde).")
        _exigir_nivel(item, "nivel", rotulo, res)
        _validar_justificativa_nivel(rotulo, item, res)
    return res


# ---------------------------------------------------------------------------
# Geração
# ---------------------------------------------------------------------------


def _validar_prova_do_gabarito(rotulo: str, item: Mapping[str, Any], res: Resultado) -> None:
    prova = item.get("prova_do_gabarito")
    if not isinstance(prova, dict):
        res.erro(f"{rotulo}: 'prova_do_gabarito' deve ser um objeto {{trecho, onde}}.")
        return
    for campo in ("trecho", "onde"):
        if not _texto_ok(prova.get(campo)):
            res.erro(f"{rotulo}: prova_do_gabarito.{campo} deve ser texto não vazio.")


def _validar_confusoes(
    rotulo: str, item: Mapping[str, Any], alternativas: Mapping[str, str] | None, res: Resultado
) -> None:
    confusoes = item.get("confusoes")
    if not isinstance(confusoes, dict):
        res.erro(f"{rotulo}: 'confusoes' deve ser um objeto {{letra_errada: confusão}}.")
        return
    for letra, texto in confusoes.items():
        if not _texto_ok(texto):
            res.erro(f"{rotulo}: confusoes.{letra} deve ser texto não vazio.")
    if alternativas is None or not _letra_valida(item.get("gabarito"), alternativas):
        return
    erradas = {letra for letra in alternativas if letra != item["gabarito"]}
    if item["gabarito"] in confusoes:
        res.erro(f"{rotulo}: 'confusoes' não deve ter a letra do gabarito ({item['gabarito']}).")
    fora = sorted(str(letra) for letra in confusoes if letra not in alternativas)
    if fora:
        res.erro(f"{rotulo}: 'confusoes' tem letra(s) que não são alternativas: {', '.join(fora)}.")
    faltam = sorted(erradas - set(confusoes))
    if faltam:
        res.aviso(f"{rotulo}: sem confusão anotada para a(s) errada(s) {', '.join(faltam)}.")


def _checar_alternativas_geradas(
    rotulo: str, alternativas: Mapping[str, str], res: Resultado
) -> None:
    for letra, texto in alternativas.items():
        if _RE_PROIBIDA.search(_sem_acento(texto).lower()):
            res.erro(f"{rotulo}: alternativa {letra} usa 'todas/nenhuma das anteriores'.")
    textos = Counter(" ".join(t.split()).lower() for t in alternativas.values())
    if any(qtd > 1 for qtd in textos.values()):
        res.erro(f"{rotulo}: há alternativas com texto idêntico.")
    tamanhos = [len(t.strip()) for t in alternativas.values()]
    razao = max(tamanhos) / min(tamanhos)
    if razao > RAZAO_MAXIMA_TAMANHO:
        res.aviso(
            f"{rotulo}: a maior alternativa tem {_num(razao)}x o tamanho da menor "
            f"(limite {_num(RAZAO_MAXIMA_TAMANHO)}x)."
        )


def _validar_questao_gerada(
    rotulo: str, item: Mapping[str, Any], res: Resultado
) -> dict[str, str] | None:
    _exigir_texto(item, "conteudo", rotulo, res)
    _exigir_texto(item, "banca", rotulo, res)
    _exigir_nivel(item, "nivel_alvo", rotulo, res)
    _exigir_texto(item, "enunciado", rotulo, res)
    alternativas = _validar_alternativas(item, rotulo, res)
    if alternativas is not None:
        _exigir_gabarito(item, rotulo, alternativas, res)
        _checar_alternativas_geradas(rotulo, alternativas, res)
    elif "gabarito" not in item:
        res.erro(f"{rotulo}: campo 'gabarito' ausente.")
    _validar_prova_do_gabarito(rotulo, item, res)
    _validar_confusoes(rotulo, item, alternativas, res)
    if item.get("origem") != "gerada_ia":
        res.erro(f"{rotulo}: 'origem' deve ser 'gerada_ia' (veio {item.get('origem')!r}).")
    _exigir_texto(item, "modelo", rotulo, res)
    return alternativas


def _conferir_lote_gerado(
    lote: Sequence[tuple[Mapping[str, Any], Mapping[str, str]]], res: Resultado
) -> None:
    """Estatísticas do lote: só considera questões com alternativas e gabarito válidos."""
    validas = [(i, a) for i, a in lote if _letra_valida(i.get("gabarito"), a)]
    total = len(validas)
    if total >= LOTE_MINIMO_MAIS_LONGA:
        mais_longas = 0
        for item, alternativas in validas:
            tamanhos = {letra: len(t.strip()) for letra, t in alternativas.items()}
            certa = tamanhos.pop(item["gabarito"])
            if certa > max(tamanhos.values()):
                mais_longas += 1
        if mais_longas / total > PROPORCAO_MAXIMA:
            res.aviso(
                f"a alternativa certa é a mais longa em {mais_longas} de {total} questões "
                f"({_pct(mais_longas / total)}; limite {_pct(PROPORCAO_MAXIMA)})."
            )
    if total >= LOTE_MINIMO_LETRAS:
        contagem = Counter(str(i["gabarito"]) for i, _ in validas)
        for letra, qtd in sorted(contagem.items()):
            if qtd / total > PROPORCAO_MAXIMA:
                res.aviso(
                    f"a letra {letra} é o gabarito de {qtd} de {total} questões "
                    f"({_pct(qtd / total)}; limite {_pct(PROPORCAO_MAXIMA)})."
                )


def validar_geracao(dados: Any) -> Resultado:
    """Valida o lote de questões geradas (formato, prova do gabarito e vícios de IA)."""
    res = Resultado()
    lote: list[tuple[Mapping[str, Any], Mapping[str, str]]] = []
    for rotulo, item in _itens(dados, res, None):
        alternativas = _validar_questao_gerada(rotulo, item, res)
        if alternativas is not None:
            lote.append((item, alternativas))
    _conferir_lote_gerado(lote, res)
    return res


# ---------------------------------------------------------------------------
# Saída e CLI
# ---------------------------------------------------------------------------

TIPOS: dict[str, Callable[[Any], Resultado]] = {
    "transcricao": validar_transcricao,
    "auditoria": validar_auditoria,
    "classificacao": validar_classificacao,
    "geracao": validar_geracao,
}


def formatar(res: Resultado, arquivo: str) -> str:
    """Texto legível: um erro ou aviso por linha e o veredito no fim."""
    linhas = [f"ERRO: {e}" for e in res.erros] + [f"AVISO: {a}" for a in res.avisos]
    veredito = "REPROVADO" if res.erros else "OK"
    linhas.append(f"{arquivo}: {len(res.erros)} erro(s), {len(res.avisos)} aviso(s). {veredito}")
    return "\n".join(linhas)


def carregar_json(caminho: Path) -> Any:
    return json.loads(caminho.read_text(encoding="utf-8"))


def _montar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m skills.validar",
        description="Valida a saída JSON de uma skill de agente. Código 1 se houver erro.",
    )
    parser.add_argument("tipo", choices=sorted(TIPOS), help="formato a validar")
    parser.add_argument("arquivo", type=Path, help="arquivo .json com a saída do agente")
    parser.add_argument(
        "--chave",
        type=Path,
        help="só para transcricao: arquivo texto com linhas 'numero letra' ('*' = anulada)",
    )
    return parser


def _validar_arquivo(tipo: str, arquivo: Path, chave: Path | None) -> Resultado:
    res = Resultado()
    try:
        dados = carregar_json(arquivo)
    except (OSError, UnicodeDecodeError) as exc:
        res.erro(f"não consegui ler {arquivo}: {exc}")
        return res
    except json.JSONDecodeError as exc:
        res.erro(f"{arquivo} não é JSON válido: {exc}")
        return res
    if chave is None:
        return TIPOS[tipo](dados)
    try:
        return validar_transcricao(dados, ler_chave(chave.read_text(encoding="utf-8")))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        res.erro(f"chave inválida ({chave}): {exc}")
        return res


def main(argv: Sequence[str] | None = None) -> int:
    parser = _montar_parser()
    args = parser.parse_args(argv)
    if args.chave is not None and args.tipo != "transcricao":
        parser.error("--chave só vale para o tipo transcricao")
    res = _validar_arquivo(args.tipo, args.arquivo, args.chave)
    print(formatar(res, str(args.arquivo)))
    return 0 if res.ok else 1


if __name__ == "__main__":
    sys.exit(main())
