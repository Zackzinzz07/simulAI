# Níveis de dificuldade

Toda questão recebe um nível de 1 a 3. O nível vale para questões reais e geradas, e é o alvo que a skill `gerar-questoes` precisa acertar.

## Critérios

| Critério | Nível 1 | Nível 2 | Nível 3 |
|---|---|---|---|
| Conceitos envolvidos | um | um | dois ou mais, cruzados |
| O que a questão pede | lembrar | entender ou aplicar | analisar um caso, combinar regras |
| Passos até a resposta | um | um ou dois | três ou mais |
| Formato típico | direta ("assinale a correta") | "exceto", "incorreta", completar lacuna | afirmativas I/II/III, V/F em sequência, caso prático |
| Alternativas erradas | fáceis de descartar | parecidas com a certa | cada uma erra num detalhe diferente |
| Texto de apoio | curto ou nenhum | médio | longo, com informação que não serve (distrator) |

Regra de desempate: vale o critério mais alto em que a questão se encaixa **de verdade**. Uma questão longa não é nível 3 por ser longa.

**Rebaixamento obrigatório:** se o enunciado entrega a resposta (define o termo que a alternativa certa nomeia, ou repete palavras só da alternativa certa), a questão é nível 1, qualquer que seja o tamanho. Esse é o defeito mais comum de questão gerada sem método.

## Exemplos

Os exemplos foram escritos para este documento. Não são questões de banca. O conteúdo é do capítulo "Estabelecimento Agropecuário" da apostila do 12º Censo Agro do IBGE.

**Nível 1.** Um conceito, cobrança direta.

> Para o Censo Agropecuário, a criação de animais para produção de carne ou leite é classificada como atividade:
> (A) industrial (B) pecuária (C) extrativista (D) aquícola (E) comercial
>
> Gabarito: B

**Nível 2.** Um conceito aplicado a casos parecidos entre si.

> Em visita a uma área rural, o recenseador encontra as situações abaixo. A única que deve ser recenseada é:
> (A) a horta no quintal de uma casa, mantida só para o consumo da família
> (B) o jardim de uma pousada, cultivado para enfeitar a recepção
> (C) os vasos de temperos de um restaurante de beira de estrada
> (D) a estufa onde um morador produz tomates para vender na feira toda semana
> (E) as árvores frutíferas de uma chácara de fim de semana, sem venda
>
> Gabarito: D. Todas as alternativas são plantações. Só a D é exploração com produção e venda.

**Nível 3.** Dois conceitos cruzados e formato de combinação.

> Analise as unidades abaixo.
> I. Uma fábrica de móveis que mantém plantio próprio de pinus para a madeira que usa.
> II. Uma cooperativa que só compra e revende leite de produtores da região.
> III. Um pesque-pague que cria tilápias em tanques e cobra por quilo pescado.
>
> Devem ser recenseadas:
> (A) I, apenas (B) II, apenas (C) III, apenas (D) I e III, apenas (E) I, II e III
>
> Gabarito: D. Em I, a indústria tem exploração florestal, e essa parte é investigada (capítulo Situações especiais). Em II não há produção, só comércio. III é aquicultura.

## Como o nível é medido

1. **Por critério:** um agente aplica a tabela acima e justifica o nível de cada critério. Duas classificações de modelos diferentes; se discordarem, a questão vai para revisão.
2. **Por pessoas reais:** com a taxa de acerto de quem usa o projeto, o nível passa a ser calibrado estatisticamente (TRI, `py-irt`).

**O que não funciona:** usar um modelo pequeno respondendo sem estudar como medida de dificuldade. No teste de 01/12/2026, ele acertou 5 de 5 questões oficiais, inclusive uma de nível 3, em 3 rodadas.
