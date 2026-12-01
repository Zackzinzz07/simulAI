---
name: gerar-questoes
description: Gera questões de concurso no padrão de uma banca, para um conteúdo do edital e um nível de dificuldade (1 a 3), a partir de uma fonte (apostila, lei, manual). Use quando faltar questão real para um conteúdo e houver fonte para provar o gabarito. Sem fonte, não gera.
---

# Gerar questões

## Objetivo

Questão que um examinador da banca aprovaria, não questão de quiz.

Defeitos clássicos da IA, que esta skill existe para evitar:

- a alternativa certa é a mais longa;
- as erradas são absurdas;
- o enunciado entrega a resposta;
- só cobra definição decorada.

## Entrada

Sem um destes itens, pare e peça o que falta.

| Item | O que é |
|---|---|
| edital | YAML em `configuracoes_editais/` e o item **literal** do conteúdo programático |
| banca | perfil em `configuracoes_bancas/`: nº de alternativas e formatos que ela usa |
| nivel | 1, 2 ou 3, pelos critérios de `docs/niveis.md` |
| quantidade | quantas questões |
| fonte | apostila, lei ou manual onde o gabarito se prova. **SEM FONTE NÃO GERA** |
| modelos | 3 a 5 questões reais da mesma banca e do mesmo conteúdo, do acervo local. Servem só para copiar formato e nível. **Nunca copie o texto** |

Quando não gerar:

- o conteúdo exige figura, mapa ou tabela que a fonte não traz em texto;
- a fonte é antiga e a regra mudou: use a versão vigente e cite a data;
- o perfil da banca pede julgamento Certo/Errado: o formato de saída e o validador ainda só cobrem múltipla escolha de 4 ou 5 alternativas.

Modelos, fontes e questões reais ficam só na máquina de quem usa. Não vão para o git.

## Método

1. **Mapear as confusões.** Leia a fonte e liste o que o candidato confunde neste conteúdo: conceitos vizinhos, exceções, prazos, quem faz o quê. Cada alternativa errada vai explorar **uma** dessas confusões.
2. **Escolher o formato pelo nível**, conforme a tabela de `docs/niveis.md`. Nível 3 é caso prático ou afirmativas que cruzam dois conceitos. Uma questão longa não é nível 3 por ser longa.
3. **Sortear o gabarito antes de escrever.** Distribua as letras do lote de forma equilibrada e escreva a certa na letra sorteada. Assim o lote não vicia em B ou C.
4. **Escrever o enunciado sem entregar a resposta.** Não defina o termo que a certa nomeia. Não repita palavras que só aparecem na certa. Um enunciado que entrega a resposta rebaixa a questão para nível 1, qualquer que seja o nível pedido.
5. **Escrever as alternativas.**
   - Tamanho e estrutura parecidos. Se a certa ficou a mais longa, encurte-a ou acrescente detalhe correto às erradas.
   - Cada errada é plausível para quem estudou pela metade, e você anota a confusão que ela explora.
   - Sem "todas as anteriores" nem "nenhuma das anteriores".
   - Sem absolutos fáceis (sempre, nunca, apenas) só nas erradas.
   - Uma única alternativa defensável como certa.
6. **Provar o gabarito** com trecho literal da fonte entre aspas e a página ou seção. Se não achar o trecho, a questão não existe: descarte.
7. **Conferir o lote:** letras espalhadas e certa quase nunca a mais longa.

## Saída

Só JSON, uma lista. Cada item:

```json
{
  "conteudo": "item literal do conteúdo programático",
  "nivel_alvo": 1,
  "enunciado": "Para o Censo Agropecuário, a criação de animais para produção de carne ou leite é classificada como atividade:",
  "alternativas": {
    "A": "industrial",
    "B": "pecuária",
    "C": "extrativista",
    "D": "aquícola",
    "E": "comercial"
  },
  "gabarito": "B",
  "prova_do_gabarito": {
    "trecho": "trecho literal da fonte, entre aspas",
    "onde": "capítulo e página ou seção"
  },
  "confusoes": {
    "A": "confunde atividade agropecuária com transformação industrial",
    "C": "confunde criação com coleta de produto nativo",
    "D": "confunde criação de animais terrestres com criação de organismos aquáticos",
    "E": "confunde produzir com comprar e vender"
  },
  "origem": "gerada_ia",
  "modelo": "identificador do modelo que gerou"
}
```

- `alternativas`: A a D ou A a E, conforme a banca. Todas com texto.
- `confusoes`: uma entrada por alternativa errada, sem a letra do gabarito.
- `origem` é sempre `gerada_ia`. Questão gerada por IA tem selo próprio e nunca se apresenta como prova real.

## Verificação (obrigatória)

Resultado de agente é hipótese até ser verificado.

1. Rode o validador:

   ```bash
   .venv/bin/python -m skills.validar geracao questoes.json
   ```

   Erro reprova o lote e volta para correção. Aviso (tamanho desigual, certa a mais longa, letra repetida demais) pede revisão: corrija ou justifique.
2. **Revisor cego de outra família de modelo.** Ele recebe enunciado, alternativas e a fonte, **sem o gabarito**, e responde. Reprova a questão se errar, se achar duas corretas ou se apontar ambiguidade.
3. Só a questão aprovada entra, e entra com o selo de questão gerada por IA.

Mudança no jeito de gerar (este método, prompt, modelo) só entra se o placar melhorar (`placar/`).
