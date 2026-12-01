"""Junta a auditoria das questões do IBGE Recenseador em `auditoria/ajustes.json`.

Uso:
    python -m scripts.consolidar_auditoria_ibge

Lê `provas_pdf/ibge_treino/auditoria/resultado/*.json` (um por lote, gerado pelo agy)
e decide, por questão marcada:
- sai do edital: gabarito errado (não se corrige gabarito por palpite), incompleta,
  fora da matéria, outra língua, desatualizada e, em Conhecimentos Técnicos, fora da
  apostila (questão do Censo Demográfico, que ensinaria cargo ou termo que não existe
  no Censo Agro);
- muda de conteúdo: conteúdo errado, para o item sugerido; fora do conteúdo em
  Português e Matemática, para "Outros assuntos da matéria".
Depois rode `scripts.importar_vinculos_ibge` (aplica a exclusão) e os exportadores.
"""

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import yaml

from scripts.exportar_questoes_edital import OUTROS, RAIZ

PASTA = RAIZ / "provas_pdf" / "ibge_treino" / "auditoria"
EDITAL = RAIZ / "configuracoes_editais" / "ibge_recenseador_conteudo_programatico.yaml"
SEMPRE_SAI = {"gabarito_errado", "incompleta", "fora_da_materia", "outro_idioma", "desatualizada"}


def main() -> None:
    materias = yaml.safe_load(EDITAL.read_text(encoding="utf-8"))["materias"]
    itens = {m: set(d["conteudos"]) for m, d in materias.items()}
    lote_da_materia = {
        "lp": "Língua Portuguesa",
        "mat": "Matemática",
        "ct": "Conhecimentos Técnicos",
    }
    excluir: dict[str, str] = {}
    conteudo: dict[str, str] = {}
    contagem: Counter = Counter()
    for arquivo in sorted((PASTA / "resultado").glob("*.json")):
        materia = lote_da_materia[arquivo.stem.split("_")[0]]
        for achado in json.loads(arquivo.read_text(encoding="utf-8")):
            chave, problema = str(achado["id"]), achado["problema"]
            sugerido = achado.get("conteudo_sugerido")
            if problema in SEMPRE_SAI or (
                problema == "fora_do_conteudo" and materia == "Conhecimentos Técnicos"
            ):
                excluir[chave] = f"{problema}: {achado.get('justificativa', '')}"
            elif problema == "conteudo_errado" and sugerido in itens[materia]:
                conteudo[chave] = sugerido
            elif problema == "fora_do_conteudo":
                conteudo[chave] = OUTROS
            else:
                contagem["ignorado_sem_item_valido"] += 1
                continue
            contagem[f"{materia[:5]} {problema}"] += 1
    for chave in excluir:
        conteudo.pop(chave, None)
    saida = PASTA / "ajustes.json"
    saida.write_text(
        json.dumps({"excluir": excluir, "conteudo": conteudo}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    print(f"excluir: {len(excluir)} | mudar de conteúdo: {len(conteudo)}")
    for chave, n in sorted(contagem.items()):
        print(f"  {chave}: {n}")


if __name__ == "__main__":
    main()
