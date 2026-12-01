---
name: transcrever-prova
description: Transcreve fielmente um caderno de prova de concurso (texto do pdftotext mais o PDF original) e o gabarito oficial para JSON, questão por questão, e confere o gabarito contra a chave oficial. Use ao importar uma prova oficial para o acervo local.
---

# Transcrever prova

## Objetivo

Passar um caderno de prova para JSON **sem mudar nada do que a banca escreveu**. Não corrija, não resuma, não invente. O que não der para ler vira `[ILEGÍVEL]`.

Lição real: em 17 cadernos transcritos assim, conferir o gabarito contra a chave oficial pegou o erro de tipo de caderno (gabarito de outra cor aplicado ao caderno). Por isso a verificação no fim é obrigatória.

## Entrada

- texto do caderno extraído com `pdftotext` (tente sem `-layout` primeiro; se as colunas se misturarem, use `-layout` e confira no PDF);
- o PDF original, para consulta onde o texto extraído falhar (colunas, símbolos, fórmulas, figuras);
- o gabarito oficial (PDF ou texto). Ele pode trazer vários tipos de caderno e vários cargos.

Provas, cadernos e o JSON gerado ficam só na máquina de quem usa (`provas_pdf/`). Não vão para o git.

## Passo a passo

1. **Identifique o `tipo_caderno`** no cabeçalho do caderno: tipo, cor ou código, do jeito que está escrito (ex.: "Tipo 1 - Branco"). O mesmo valor vai em todas as questões.
2. **Localize no gabarito oficial o bloco do tipo e do cargo deste caderno.** Só ele vale. Os outros blocos têm a mesma numeração e outras letras.
3. **Transcreva cada questão** com os campos abaixo.
4. **Grave a chave oficial** num arquivo texto, uma linha por questão, copiada do bloco do passo 2: `numero letra`, e `*` quando a questão foi anulada. Exemplo:

   ```text
   1 C
   2 A
   3 *
   ```

   Monte a chave direto do gabarito oficial, nunca a partir do seu JSON. Ela existe para conferir o JSON.
5. **Verifique** (seção abaixo).

## Formato

Só JSON, uma lista, uma entrada por questão, na ordem do caderno:

```json
{
  "numero": 12,
  "secao": "Língua Portuguesa",
  "texto_base": "texto de apoio completo, ou null",
  "enunciado": "enunciado literal",
  "alternativas": {"A": "...", "B": "...", "C": "...", "D": "...", "E": "..."},
  "gabarito": "C",
  "anulada": false,
  "depende_figura": false,
  "figura": null,
  "conteudo": null,
  "tipo_caderno": "Tipo 1 - Branco"
}
```

| Campo | Regra |
|---|---|
| `numero` | inteiro, o número da questão no caderno |
| `secao` | a disciplina como está no caderno |
| `texto_base` | texto de apoio completo e literal, ou `null` se não houver. Se vários itens usam o mesmo texto, repita o texto em cada um |
| `enunciado` | literal, **sem o número** da questão e sem cabeçalho nem rodapé |
| `alternativas` | letras maiúsculas consecutivas: `A` a `E`, ou `A` a `D` se a prova tiver 4. Todas com texto |
| `gabarito` | a letra oficial. `null` se a questão foi anulada |
| `anulada` | `true` só se o gabarito oficial a anulou |
| `depende_figura` | `true` se a resposta precisa de figura, gráfico, mapa ou tabela que não veio em texto |
| `figura` | descrição objetiva do que a figura mostra, ou `null`. Com `depende_figura` verdadeiro, descreva |
| `conteudo` | o item do edital que corresponde **diretamente** à questão, copiado literal. `null` se não houver correspondência clara. Não chute |
| `tipo_caderno` | o tipo, cor ou código do passo 1 |

## Regras de fidelidade

- Copie o texto como está, inclusive erro de português, termo estranho e pontuação da banca.
- Não resuma texto de apoio nem enunciado. Não complete o que faltar.
- Remova só o que é do papel e não da prova: número da questão, cabeçalho, rodapé, número de página e numeração de linha na margem do texto de apoio.
- Junte quebras de linha do PDF no meio de frase. Palavra hifenizada pelo fim de linha ("co-\nmo") volta inteira. Mantenha quebra de parágrafo como `\n`.
- Trecho que o texto extraído estragou e você não consegue ler no PDF vira `[ILEGÍVEL]`. Não adivinhe.
- Não resolva a questão. O `gabarito` vem do gabarito oficial, nunca da sua resposta. Se o oficial discordar do que você acha certo, vale o oficial.
- Gabarito preliminar e definitivo: use o definitivo e avise quem pediu se só tiver o preliminar.

## Verificação (obrigatória)

Resultado de agente é hipótese até ser verificado.

```bash
.venv/bin/python -m skills.validar transcricao prova.json --chave chave.txt
```

O script confere:

- o JSON é uma lista e cada campo tem o tipo certo;
- alternativas em letras consecutivas, com texto;
- gabarito entre as alternativas (ou `null` só se `anulada`);
- o gabarito de cada número contra a chave, listando as divergências.

Erro reprova: corrija e rode de novo. Divergência com a chave quase sempre é tipo de caderno errado ou questão deslocada; volte ao passo 2.

Avisos pedem olhar: `[ILEGÍVEL]` para conferir no PDF, enunciado que parece ter o número da questão, figura sem descrição, número de questão faltando na chave.

Só importe para o acervo o JSON com **zero erros**.
