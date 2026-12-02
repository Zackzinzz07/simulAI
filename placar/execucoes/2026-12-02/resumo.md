# Placar, rodada 1 (02/12/2026)

**Status: preliminar.** Falta a revisão humana às cegas (20% de cada lado) e um segundo avaliador de outra família.

O NotebookLM foi rodado à mão pelo autor, num caderno só com a apostila, com o mesmo pedido do B1 (prompts em `placar/README.md`). A resposta foi usada como saiu; só o formato foi ajustado (barras de escape do Markdown). Os números abaixo são do avaliador cego automático.

## Configuração

| Item | Valor |
|---|---|
| Concurso | IBGE Recenseador, PSS 03/2026, banca Cesgranrio |
| Capítulos | Estrutura Organizacional Censitária, Instrumentos de trabalho, Estabelecimento Agropecuário |
| Questões | 15 por capítulo e por lado (45 por lado, 135 no lote cego) |
| Lado A | Questões de provas oficiais do IBGE, auditadas (26 da Cesgranrio, 19 de FGV, IBFC, IBADE e Instituto Avalia) |
| Lado B1 | Gemini 4 Hydrogen (high), via `agy`, pedido simples, rodando numa pasta vazia (sem apostila e sem o repositório) |
| Lado B2 | O mesmo Gemini 4 Hydrogen (high), seguindo `skills/gerar-questoes/SKILL.md`, com o recorte da apostila, `docs/niveis.md`, `configuracoes_bancas/cesgranrio.yaml` e 9 questões reais da Cesgranrio de **outros** capítulos como modelo |
| Avaliador cego | Claude Sonnet 5.5 (família diferente do gerador), via `claude-work`, com `placar/rubrica.md` e o recorte do capítulo; sem gabarito e sem saber a origem |
| Nível obtido | Dado pelo mesmo avaliador, pelos critérios de `docs/niveis.md` (nesta rodada não houve passagem separada pela skill `classificar-conteudo`) |
| Revisor cego interno do B2 | Não usado nesta rodada: seria um Claude, a mesma família do avaliador, e o filtro favoreceria o B2 por construção |

## Resultado (4 lados no mesmo lote cego, 180 questões)

| Métrica | A (oficial) | B1 (Gemini sem método) | B1 extra (NotebookLM com a apostila) | B2 (Gemini com método) |
|---|---|---|---|---|
| Questões avaliadas | 45 | 45 | 45 | 45 |
| Gabarito confirmado pelo avaliador cego | 98% | 100% | 100% | 100% |
| **Questão aproveitável** | 36% | 29% | 22% | **98%** |
| Aproveitável sem contar "fora do escopo" | 76% | 69% | 33% | 98% |
| Nota das alternativas erradas (1 a 5) | 3,04 | 3,18 | 2,40 | 3,84 |
| Nota de clareza do enunciado (1 a 5) | 3,58 | 3,93 | 4,00 | 4,00 |
| Nota de aderência à banca (1 a 5) | 3,69 | 3,73 | 3,18 | 4,13 |
| Defeito: erro de gabarito ou duas certas | 2% | 0% | 0% | 0% |
| Defeito: enunciado entrega a resposta | 4% | 11% | 7% | 2% |
| Defeito: termo absoluto denuncia a resposta | 4% | 24% | 36% | 11% |
| Defeito: cobra o que não está no recorte | 47% | 53% | 29% | 0% |
| Defeito: certa é a mais longa (script) | 20% | 31% | 56% | 2% |
| Nível obtido = nível pedido | n/a | 31% | 4% | 53% |
| Rebaixada para nível 1 | 64% | 49% | 78% | 29% |
| Nível obtido médio (pedido: 2,5) | 1,38 | 1,67 | 1,22 | 2,02 |

Distribuição do gabarito no NotebookLM: equilibrada em Estrutura; B em 6 de 15 e E em nenhuma em Instrumentos; B e C em 12 de 15 e nenhuma D ou E em Estabelecimento. B1 e B2 saíram com 3 de cada letra por capítulo.

Custo de geração (tokens totais do `agy`, por capítulo): B1 de 75 mil a 82 mil, B2 de 70 mil a 85 mil. A maior parte é o prompt de sistema do próprio `agy`; o método quase não muda o custo. Avaliação cega dos 4 lados: US$ 2,16 (3 chamadas). Uma primeira avaliação só com A, B1 e B2 (US$ 1,98) deu o mesmo quadro: aproveitável 36%, 24% e 93%.

## Leitura

1. **O método resolve o defeito mais perigoso da IA sem método: inventar conteúdo.** Metade das questões do B1 cobra coisas que não estão na apostila (funções, procedimentos e regras plausíveis, mas inventadas). O B2 teve zero, porque todo gabarito precisa de um trecho literal da fonte, e os 45 trechos citados foram conferidos por script contra a apostila.
2. **O B1 acerta o gabarito porque a questão é fácil, não porque é boa.** Em 36% das questões do B1, um termo absoluto denuncia a resposta, e em 31% a certa é a mais longa. O avaliador acerta sem precisar saber o conteúdo.
3. **O lado A mostra um problema real do concurso, não da prova oficial.** 47% das questões oficiais são de censos anteriores (Demográfico 2010, Agro 2006) e cobram o que a apostila do 12º Censo não traz mais. Para este edital quase não existe questão real atualizada, e é aí que a geração com método faz sentido.
4. **Ter a fonte não basta.** O NotebookLM, com a apostila inteira, inventa menos que o Gemini puro, mas faz as piores alternativas erradas do placar (nota 2,40; 26 de 45 abaixo de 3), põe a certa como a mais longa em 56% das questões e erra o nível em 96%. Mesmo sem contar o defeito "fora do escopo", só 33% das questões dele são aproveitáveis, contra 98% do método. O ganho do simulAI vem do método, não da fonte.
5. **Nível ainda é o ponto fraco do método.** O B2 acerta o nível pedido em só 49% das questões e fica, em média, em 1,98 quando o pedido era 2,5. É o próximo alvo de melhoria, e ele só entra se o placar subir.

## Limitações desta rodada

- Um único avaliador automático; a revisão humana às cegas ainda não foi feita.
- O avaliador julga "fora do escopo" contra o recorte do capítulo. O NotebookLM tinha a apostila inteira e puxou casos de outros capítulos (produtor sem área, boitel, herança), que estão certos mas foram marcados fora do escopo; por isso a linha "aproveitável sem contar fora do escopo".
- O recorte perdeu os quadros visuais da apostila (páginas 54 e 55 de Estabelecimento), então algumas regras que estão na apostila aparecem como "fora do recorte". Isso afeta todos os lados menos o B2, que só podia citar o recorte.
- O recorte veio de PDF em duas colunas, com linhas intercaladas, e os quadros visuais da apostila ficaram de fora.
- 4 alternativas nas questões da Cesgranrio de 2010 denunciam o lado A ao avaliador.
- As questões e os recortes ficam fora do repositório (`provas_pdf/`, ignorado pelo git); hashes SHA-256 das entradas em `hashes.txt`.
