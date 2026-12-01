---
name: classificar-conteudo
description: Dá a cada questão o item do edital que ela cobre (texto exato) e o nível de dificuldade de 1 a 3, aplicando os critérios de docs/niveis.md, com justificativa por critério e a regra de rebaixamento. Use para classificar questões reais ou geradas antes de montar simulado por nível.
---

# Classificar conteúdo e nível

## Objetivo

Para cada questão, responder duas coisas:

1. **Qual item do edital ela cobre**, com o texto exato do conteúdo programático.
2. **Qual o nível (1, 2 ou 3)**, medido por critérios objetivos de `docs/niveis.md`. Leia esse arquivo antes de começar.

O nível não se mede pelo chute de um modelo pequeno respondendo sem estudar. Isso foi testado e não funcionou (acertou 5 de 5 questões oficiais, inclusive uma de nível 3).

## Entrada

Para cada questão: `id`, `texto_base`, `enunciado`, `alternativas`, `gabarito`. O gabarito entra porque só com ele dá para saber se o enunciado entrega a resposta.

Mais os conteúdos do edital da matéria (texto literal, de `configuracoes_editais/*_conteudo_programatico.yaml`).

## Conteúdo

- Escolha o item do edital que corresponde **diretamente** à questão e copie o texto **exato**. Não resuma nem parafraseie.
- Se mais de um item serve, fique com o mais específico.
- Se nenhum item corresponde com clareza, use `null`. Não force.

## Nível

Aplique a tabela de `docs/niveis.md` critério por critério:

| Critério | Nível 1 | Nível 2 | Nível 3 |
|---|---|---|---|
| Conceitos envolvidos | um | um | dois ou mais, cruzados |
| O que a questão pede | lembrar | entender ou aplicar | analisar um caso, combinar regras |
| Passos até a resposta | um | um ou dois | três ou mais |
| Formato típico | direta | "exceto", "incorreta", lacuna | afirmativas I/II/III, V/F em sequência, caso prático |
| Alternativas erradas | fáceis de descartar | parecidas com a certa | cada uma erra num detalhe diferente |
| Texto de apoio | curto ou nenhum | médio | longo, com distrator |

Regras:

- **Desempate:** vale o critério mais alto em que a questão se encaixa **de verdade**. Questão longa não é nível 3 por ser longa.
- **Rebaixamento obrigatório:** se o enunciado entrega a resposta (define o termo que a alternativa certa nomeia, ou repete palavras só da certa), a questão é **nível 1**, qualquer que seja o tamanho. Registre isso no campo `pedido`, começando por `REBAIXADA:`.
- Justifique cada um dos cinco critérios, dizendo a que nível cada um aponta e por quê. Escreva de forma que outra pessoa refaça a conta.

## Saída

Só JSON, uma lista, uma entrada por questão:

```json
{
  "id": 4821,
  "conteudo": "texto exato do item do edital",
  "nivel": 2,
  "justificativa_nivel": {
    "conceitos": "nível 2: um conceito (estabelecimento agropecuário) aplicado a casos",
    "pedido": "nível 2: aplicar a regra a situações parecidas",
    "passos": "nível 2: identificar a regra e descartar quatro casos",
    "formato": "nível 2: 'a única que deve ser recenseada'",
    "alternativas": "nível 2: todas são plantações, só uma tem produção e venda"
  }
}
```

Os cinco critérios são obrigatórios e sempre os mesmos: `conceitos`, `pedido`, `passos`, `formato`, `alternativas`. O `texto_base` entra na análise de `conceitos` e de `alternativas` quando houver distrator.

## Verificação (obrigatória)

Resultado de agente é hipótese até ser verificado.

1. Rode o validador em cada classificação:

   ```bash
   .venv/bin/python -m skills.validar classificacao classificacao_modelo_a.json
   ```

2. **Faça duas classificações com modelos de famílias diferentes**, cada uma sem ver a outra.
3. Junte as duas pelo `id`. Onde `nivel` ou `conteudo` forem diferentes, a questão vai para **revisão humana**. Não tire média e não escolha um lado.
4. Só as concordantes recebem nível e conteúdo.

Quando houver respostas de pessoas reais, o nível passa a ser calibrado estatisticamente (TRI) e esta classificação vira o ponto de partida.
