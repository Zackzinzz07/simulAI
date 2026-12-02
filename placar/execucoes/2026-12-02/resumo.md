# Placar, rodada 1 (02/12/2026)

**Status: preliminar.** Falta a revisão humana às cegas (20% de cada lado) e um segundo avaliador de outra família. Os números abaixo são do avaliador cego automático.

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

## Resultado

| Métrica | A (oficial) | B1 (sem método) | B2 (com método) |
|---|---|---|---|
| Questões avaliadas | 45 | 45 | 45 |
| Gabarito confirmado pelo avaliador cego | 98% | 100% | 100% |
| **Questão aproveitável** | 36% | 24% | **93%** |
| Nota das alternativas erradas (1 a 5) | 3,09 | 3,02 | 3,69 |
| Nota de clareza do enunciado (1 a 5) | 3,44 | 3,78 | 3,98 |
| Nota de aderência à banca (1 a 5) | 3,53 | 3,31 | 3,91 |
| Defeito: erro de gabarito ou duas certas | 4% | 0% | 0% |
| Defeito: enunciado entrega a resposta | 2% | 11% | 7% |
| Defeito: termo absoluto denuncia a resposta | 0% | 36% | 11% |
| Defeito: cobra o que não está na apostila | 47% | 51% | 0% |
| Defeito: certa é a mais longa (script) | 20% | 31% | 2% |
| Nível obtido = nível pedido | n/a | 33% | 49% |
| Rebaixada para nível 1 | 60% | 44% | 29% |
| Nível obtido médio (pedido: 2,5) | 1,49 | 1,71 | 1,98 |

Por capítulo, questões aproveitáveis: B2 15, 14 e 13 de 15; B1 5, 3 e 3; A 9, 3 e 4.

Custo de geração (tokens totais do `agy`, por capítulo): B1 de 75 mil a 82 mil, B2 de 70 mil a 85 mil. A maior parte é o prompt de sistema do próprio `agy`; o método quase não muda o custo. Avaliação cega: US$ 1,98 no total (3 chamadas).

## Leitura

1. **O método resolve o defeito mais perigoso da IA sem método: inventar conteúdo.** Metade das questões do B1 cobra coisas que não estão na apostila (funções, procedimentos e regras plausíveis, mas inventadas). O B2 teve zero, porque todo gabarito precisa de um trecho literal da fonte, e os 45 trechos citados foram conferidos por script contra a apostila.
2. **O B1 acerta o gabarito porque a questão é fácil, não porque é boa.** Em 36% das questões do B1, um termo absoluto denuncia a resposta, e em 31% a certa é a mais longa. O avaliador acerta sem precisar saber o conteúdo.
3. **O lado A mostra um problema real do concurso, não da prova oficial.** 47% das questões oficiais são de censos anteriores (Demográfico 2010, Agro 2006) e cobram o que a apostila do 12º Censo não traz mais. Para este edital quase não existe questão real atualizada, e é aí que a geração com método faz sentido.
4. **Nível ainda é o ponto fraco do método.** O B2 acerta o nível pedido em só 49% das questões e fica, em média, em 1,98 quando o pedido era 2,5. É o próximo alvo de melhoria, e ele só entra se o placar subir.

## Limitações desta rodada

- Um único avaliador automático; a revisão humana às cegas ainda não foi feita.
- O avaliador e o B2 tinham o recorte da apostila e o B1 não, de modo que o defeito "fora da apostila" pesa contra o B1 por construção. O lado NotebookLM (IA com a apostila, sem o método) separa esse efeito e entra na próxima rodada.
- O recorte veio de PDF em duas colunas, com linhas intercaladas, e os quadros visuais da apostila ficaram de fora.
- 4 alternativas nas questões da Cesgranrio de 2010 denunciam o lado A ao avaliador.
- As questões e os recortes ficam fora do repositório (`provas_pdf/`, ignorado pelo git); hashes SHA-256 das entradas em `hashes.txt`.
