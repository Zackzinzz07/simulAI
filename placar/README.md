# Placar

O placar é o teste comparativo que decide se uma mudança no jeito de gerar questões entra no simulAI. Nenhuma alteração em `skills/gerar-questoes/`, nos prompts de geração ou no fluxo de revisão é aceita sem passar por este protocolo e melhorar o resultado sem piorar a correção do gabarito.

## Os três lados comparados

| Lado | Origem das questões | Como são produzidas | Papel no placar |
|---|---|---|---|
| **A** | Provas oficiais (auditadas) | Questões reais de concursos anteriores da banca, com gabarito definitivo conferido | Referência de teto e estilo real de prova |
| **B1** | IA sem método | Prompt simples (ex.: "crie 15 questões de X"), sem exemplos reais, sem regra de distrator e sem revisor | Linha de base do que um concurseiro faz hoje |
| **B2** | IA com método do projeto | Fluxo de `skills/gerar-questoes/SKILL.md`: exemplos reais, distratores baseados em confusões reais, nível alvo (`docs/niveis.md`), trecho da fonte que prova o gabarito e revisor cego | Método oficial do simulAI (ou candidato a substituí-lo em um PR) |

Quando um PR propõe mudança no método, o placar compara o **B2 candidato** contra o **B2 atual** (mantendo A e B1 da mesma linha de base ou reexecutando se o alvo mudar).

---

## Alvo do primeiro placar

- **Concurso:** IBGE Recenseador 2026, banca Cesgranrio (`configuracoes_editais/ibge_recenseador_conteudo_programatico.yaml`, Edital nº 03/2026).
- **Matéria e fonte:** Conhecimentos Técnicos, apostila oficial do 12º Censo Agropecuário, Florestal e Aquícola (IBGE/ENCE/CTA, disponibilizada no site da Cesgranrio).
- **Conteúdos selecionados (3 capítulos da apostila):**
  1. `Estrutura Organizacional Censitária`
  2. `Instrumentos de trabalho`
  3. `Estabelecimento Agropecuário`
- **Por que esses três:** são os capítulos com mais questão de prova oficial auditada no acervo de teste (33, 23 e 24; dessas, 10, 7 e 9 da Cesgranrio). A primeira escolha ("Produtores sem área", "Situações especiais" e "Orientações de navegação") tinha 1, 2 e 1 questões oficiais, o que deixaria o Lado A vazio.
- **Volume por conteúdo e por lado:** 15 questões por conteúdo em cada lado (45 questões por lado).
- **Distribuição de nível pedida:** 8 no nível 2 e 7 no nível 3 em `Estrutura Organizacional Censitária` e `Instrumentos de trabalho`; 7 no nível 2 e 8 no nível 3 em `Estabelecimento Agropecuário` (por lado: 23 no nível 2 e 22 no nível 3).
- **Lado A:** as 15 questões oficiais de cada capítulo, Cesgranrio primeiro e as demais bancas sorteadas com semente fixa.
- **Modelos para o B2:** questões oficiais da Cesgranrio de **outros** capítulos, para o método aprender o jeito da banca sem ver as questões do Lado A.
- **Lado B1 extra (NotebookLM):** a mesma IA da família Gemini, mas com a apostila carregada como fonte e sem o método. É o que um concurseiro cuidadoso faz hoje, e separa o ganho que vem de "ter a fonte" do ganho que vem do método.

### Regra para o Lado A quando faltar questão oficial idêntica

Questões de edições anteriores do Censo Agropecuário ou de processos seletivos do IBGE pela mesma banca entram no Lado A se forem oficiais, auditadas e aderentes ao conteúdo da apostila. Se algum dos três capítulos tiver menos de 15 questões reais auditadas disponíveis no acervo local, registra-se o `N` real de A naquele capítulo e mantém-se 15 para B1 e B2, reportando o `N` explícito em todas as tabelas sem completar A com questão de agregador não verificada.

---

## Protocolo passo a passo

1. **Congelar entradas da rodada.**
   - Extrair apenas os trechos da apostila oficial referentes aos três conteúdos alvo.
   - Selecionar e auditar o conjunto do Lado A (gabarito definitivo conferido e classificação de nível por `docs/niveis.md`).
   - Registrar versões de `skills/gerar-questoes/SKILL.md`, `skills/validar.py`, skill `classificar-conteudo`, modelos usados e hash SHA-256 dos arquivos de entrada no manifesto da execução.

2. **Gerar Lado B1 (sem método).**
   - Executar o modelo gerador com prompt simples por conteúdo e nível alvo, sem exemplos reais de prova, sem lista de confusões comuns, sem exigência de trecho comprobatório e sem revisor interno.
   - Rodar via CLI com `--output-format json` (`claude` ou `agy`) para capturar tokens exatos, custo e duração de cada chamada.

3. **Gerar Lado B2 (com método).**
   - Executar o fluxo completo de `skills/gerar-questoes/SKILL.md` usando o recorte da apostila, exemplos reais da Cesgranrio, planejamento de alternativas erradas, nível alvo (2 ou 3), exigência de trecho literal da apostila que prova o gabarito e passagem pelo revisor cego interno antes da saída final.
   - Capturar `--output-format json` de todas as etapas (geração, revisão e eventuais novas tentativas) para somar o custo total do lado.

4. **Validar formato e regras mecânicas (`skills/validar.py`).**
   - Passar todas as saídas de B1 e B2 pelo validador `skills/validar.py` (estrutura de 5 alternativas A a E, ausência de duplicatas, gabarito válido, campos obrigatórios e presença de trecho comprobatório quando exigido pelo método).
   - Questões reprovadas por `skills/validar.py` permanecem registradas no lote bruto para entrar no denominador da taxa de aproveitamento e do custo por questão aproveitável.

5. **Classificar o nível obtido (`classificar-conteudo`).**
   - Submeter todas as questões (A, B1 e B2) que passaram na etapa estrutural à skill `classificar-conteudo`, que atribui nível 1, 2 ou 3 pelos critérios objetivos de `docs/niveis.md`, sem ver o nível pedido na geração.

6. **Anonimizar e embaralhar.**
   - Remover qualquer selo de origem, trecho comprobatório, justificativa do autor, nome de arquivo e metadado de modelo.
   - Padronizar a formatação tipográfica (enunciado e alternativas A a E) e atribuir IDs opacos aleatórios em ordem embaralhada para formar o lote cego único.

7. **Executar correção às cegas (modelo + pessoa).**
   - Enviar o lote cego ao modelo avaliador (obrigatoriamente de família diferente da família que gerou B1 e B2) seguindo `placar/rubrica.md`.
   - Sortear a amostra estratificada para revisão humana às cegas (conferência contra a apostila oficial e preenchimento da mesma rubrica).

8. **Consolidar métricas e emitir veredito.**
   - Reassociar os IDs opacos aos lados A, B1 e B2, calcular todas as métricas, preencher as tabelas padrão e registrar o veredito em `placar/execucoes/AAAA-MM-DD/resumo.md`.

---

## Correção às cegas e revisão humana

- **Cegamento estrito:** o avaliador recebe apenas o ID opaco, o enunciado, as cinco alternativas (A a E) e o recorte da apostila oficial do conteúdo correspondente. Não recebe gabarito declarado, não recebe trecho escolhido pelo gerador e não sabe se a questão veio de A, B1 ou B2.
- **Família de modelo diferente:** o avaliador cego deve pertencer a outra família de modelo em relação ao gerador (ex.: se B1 e B2 foram gerados com modelos da família Claude, a avaliação cega usa família Gemini ou OpenAI; se gerados com Gemini, a avaliação cega usa Claude ou OpenAI). Isso reduz o viés de preferência estilística pelo próprio texto.
- **Resolução em duas fases:** primeiro o avaliador resolve a questão de forma independente e registra sua resposta e raciocínio; só depois o script de consolidação confronta a resposta do avaliador com o gabarito declarado para evitar racionalização retroativa.
- **Amostra revisada por pessoa:** um revisor humano avalia às cegas no mínimo 20% das questões de cada lado (no primeiro placar de 45 por lado, ao menos 9 questões por lado: 3 por conteúdo, cobrindo os níveis 2 e 3), confrontando diretamente com a apostila oficial. Qualquer divergência de gabarito entre o avaliador cego e o gabarito declarado também vai obrigatoriamente para desempate humano.

---

## Métricas e fórmulas

Todas as métricas abaixo são calculadas separadamente para os lados **A**, **B1** e **B2**.

### 1. Taxa de gabarito correto

Proporção de questões cujo gabarito declarado está factualmente correto (sem dupla resposta válida e sem erro conceitual frente à apostila oficial ou chave oficial), apurada após resolução cega e desempate humano.

$$\text{Taxa\_gabarito} = \frac{Q_{\text{gabarito\_correto}}}{Q_{\text{avaliadas}}}$$

### 2. Taxa de questão aproveitável

Proporção de questões do lote que passa simultaneamente no validador automático (`skills/validar.py`) e no crivo do revisor cego segundo `placar/rubrica.md` (gabarito correto, zero defeitos críticos e notas mínimas exigidas na rubrica).

$$\text{Taxa\_aproveitavel} = \frac{Q_{\text{aproveitaveis}}}{Q_{\text{total\_geradas}}}$$

Onde $Q_{\text{aproveitaveis}}$ é o total de questões com `validar_py = ok`, `gabarito_correto = true`, `defeitos_criticos = 0`, `nota_alternativas_erradas >= 3`, `nota_clareza >= 3` e `nota_banca >= 3`.

### 3. Nota das alternativas erradas (1 a 5)

Média das notas atribuídas pelo avaliador cego à qualidade dos distratores na escala de 1 a 5 definida em `placar/rubrica.md` (reportar também desvio padrão e mediana).

$$\text{Nota\_distratores} = \frac{1}{N} \sum_{i=1}^{N} \text{nota\_distratores}_i$$

### 4. Acerto de nível (obtido vs pedido)

Compara o nível pedido na geração (2 ou 3) com o nível obtido de forma independente pela skill `classificar-conteudo` (baseada em `docs/niveis.md`). Reportam-se a taxa de acerto exato, o desvio médio absoluto e a taxa de rebaixamento para o nível 1.

$$\text{Acerto\_nivel} = \frac{Q_{\text{nivel\_obtido} = \text{nivel\_pedido}}}{Q_{\text{com\_nivel\_pedido}}}$$

$$\text{MAE\_nivel} = \frac{1}{N} \sum_{i=1}^{N} |\text{nivel\_obtido}_i - \text{nivel\_pedido}_i|$$

$$\text{Taxa\_rebaixamento\_N1} = \frac{Q_{\text{nivel\_obtido} = 1}}{Q_{\text{com\_nivel\_pedido}}}$$

### 5. Defeitos de questão fraca

Proporção de questões com defeitos objetivos de construção, medidos por script e pelo avaliador cego:

- **Certa é a mais longa:** o texto da alternativa correta tem comprimento (em caracteres, sem espaços extras) superior a 1,25 vez a média das quatro erradas e é estritamente maior que todas as alternativas erradas.
- **Enunciado entrega a resposta:** o enunciado define o termo nomeado na alternativa correta ou repete palavra-chave exclusiva da alternativa correta (regra de rebaixamento obrigatório de `docs/niveis.md`).
- **Pista de termo absoluto:** marcadores como "sempre", "nunca", "exclusivamente" ou "apenas" aparecem em pelo menos duas alternativas erradas e em nenhuma correta (ou vice-versa como pista óbvia).
- **Dupla resposta ou nenhuma correta:** mais de uma alternativa atende ao comando ou nenhuma é respaldada pela apostila.

$$\text{Taxa\_defeito}_d = \frac{Q_{\text{defeito}_d}}{Q_{\text{avaliadas}}} \qquad \text{Taxa\_com\_defeito} = \frac{Q_{\text{ao\_menos\_1\_defeito}}}{Q_{\text{avaliadas}}}$$

### 6. Custo em tokens e reais por questão aproveitável

Medido a partir da saída estruturada `--output-format json` de `claude` e `agy`, somando todas as chamadas necessárias para produzir o lote daquele lado (geração inicial, revisor cego interno do B2 e eventuais regenerações após falha em `skills/validar.py`). Não inclui o custo do avaliador cego externo do placar, que é custo de auditoria do benchmark.

$$\text{Tokens\_por\_aproveitavel} = \frac{\sum \text{tokens\_entrada} + \sum \text{tokens\_saida}}{Q_{\text{aproveitaveis}}}$$

$$\text{Custo\_BRL\_por\_aproveitavel} = \frac{\text{Custo\_total\_USD} \times \text{Cotacao\_BRL\_USD}}{Q_{\text{aproveitaveis}}}$$

Se $Q_{\text{aproveitaveis}} = 0$, o custo por questão aproveitável é tratado como indefinido (falha total do método naquele recorte). Registrar separadamente tokens de entrada, leitura de cache, escrita de cache e tokens de saída.

### 7. Custo marginal para o 1º, 10º e 100º usuário

Modela a diferença estrutural entre reutilizar questão oficial auditada e gerar questão por IA para cada usuário:

- **Lado A (questão real auditada):** tem custo fixo único $C_{\text{fixo\_A}}$ (coleta, transcrição e auditoria do lote) pago uma única vez e reaproveitado por todos os usuários. O custo marginal do usuário $u \ge 2$ para o mesmo conjunto é $0$ (desprezando armazenamento/PDF, que é idêntico nos três lados). O custo médio por usuário para $u$ usuários é:

$$C_{\text{medio\_A}}(u) = \frac{C_{\text{fixo\_A}}}{u}$$

- **Lados B1 e B2 (geração por usuário):** quando cada usuário gera seu próprio lote sob demanda, o custo é pago por usuário. Se $C_{\text{lote}}$ é o custo de gerar o lote equivalente (com a taxa de aproveitamento medida do lado), o custo marginal de cada novo usuário é constante:

$$C_{\text{marginal}}(u) = C_{\text{lote}} \qquad C_{\text{total}}(u) = u \times C_{\text{lote}}$$

Calcula-se o custo total, o custo marginal no usuário $u$ e o custo médio por usuário para $u = 1$, $u = 10$ e $u = 100$ (considerando um caderno padrão equivalente a 45 questões aproveitáveis). Se o projeto passar a armazenar e reaproveitar questões modelo já validadas entre usuários, esse cenário de cache compartilhado deve ser reportado em linha separada, sem substituir a conta de geração por usuário.

---

## Ameaças à validade

1. **Contaminação de treino (modelos já viram provas antigas):** em teste registrado em 01/12/2026 (`README.md` e `docs/niveis.md`), um modelo pequeno acertou 5 de 5 questões oficiais do IBGE sem estudar, inclusive a questão de nível 3, ao longo de 3 rodadas. Portanto, taxa de acerto de um modelo ao responder questões oficiais não mede dificuldade real nem prova compreensão; mede apenas memorização ou facilidade para IA. Por isso o nível no placar é avaliado por critérios estruturais (`docs/niveis.md`) e posteriormente por pessoas reais (TRI), nunca por acerto de modelo pequeno.
2. **Viés do avaliador:** um modelo avaliador pode favorecer construções textuais típicas de sua própria família ou reconhecer pistas sutis de texto gerado por IA. Mitigações obrigatórias: cegamento sem metadados, avaliador de família diferente do gerador, rubrica objetiva em `placar/rubrica.md` e revisão humana em amostra estratificada.
3. **Amostra pequena e foco em uma banca/matéria:** o primeiro placar usa 45 questões por lado em três capítulos de Conhecimentos Técnicos da Cesgranrio. Diferenças pequenas entre variantes de B2 podem ser ruído estocástico ou específicas dessa apostila. Reportar sempre contagens absolutas junto com percentuais e expandir o conjunto de referência para outras matérias e bancas antes de generalizar conclusões amplas.
4. **Variabilidade entre execuções:** geração por LLM é estocástica. Mudanças com ganho marginal próximo da margem de erro devem ser rodadas mais de uma vez ou em mais conteúdos antes do aceite.

---

## Formato das tabelas de resultado

Toda execução em `placar/execucoes/AAAA-MM-DD/resumo.md` deve preencher exatamente as quatro tabelas abaixo.

### Tabela 1: Comparativo geral por lado

| Métrica | Lado A (Oficial) | Lado B1 (Sem método) | Lado B2 (Método atual) | B2 Candidato (se PR) |
|---|---:|---:|---:|---:|
| Questões no lote ($Q_{\text{total}}$) | | | | |
| Aprovadas em `skills/validar.py` | | | | |
| Taxa de gabarito correto (%) | | | | |
| Taxa de questão aproveitável (%) | | | | |
| Nota alternativas erradas (1-5, média) | | | | |
| Nota clareza do enunciado (1-5, média) | | | | |
| Nota aderência à banca (1-5, média) | | | | |
| Acerto de nível (%) | | | | |
| Desvio médio de nível (MAE) | | | | |
| Rebaixadas para nível 1 (%) | | | | |
| Defeito: certa é a mais longa (%) | | | | |
| Defeito: enunciado entrega resposta (%) | | | | |
| Qualquer defeito de questão fraca (%) | | | | |
| Tokens por questão aproveitável | | | | |
| Custo por questão aproveitável (R$) | | | | |

### Tabela 2: Quebra por conteúdo e nível pedido

| Lado | Conteúdo | Nível pedido | $Q_{\text{total}}$ | Gabarito correto (%) | Aproveitáveis (%) | Nota distratores | Acerto nível (%) |
|---|---|---|---:|---:|---:|---:|---:|
| B1 / B2 | Produtores sem área | 2 | 8 | | | | |
| B1 / B2 | Produtores sem área | 3 | 7 | | | | |
| B1 / B2 | Situações especiais | 2 | 7 | | | | |
| B1 / B2 | Situações especiais | 3 | 8 | | | | |
| B1 / B2 | Orientações de navegação para o trabalho em campo | 2 | 8 | | | | |
| B1 / B2 | Orientações de navegação para o trabalho em campo | 3 | 7 | | | | |

### Tabela 3: Custo marginal para 1, 10 e 100 usuários (caderno de 45 questões aproveitáveis)

| Lado | Custo 1º usuário (R$) | Custo marginal no 10º (R$) | Custo acumulado 10 usuários (R$) | Custo marginal no 100º (R$) | Custo acumulado 100 usuários (R$) |
|---|---:|---:|---:|---:|---:|
| A (Oficial auditada) | | 0,00 | | 0,00 | |
| B1 (IA sem método) | | | | | |
| B2 (IA com método) | | | | | |

### Tabela 4: Auditoria humana vs avaliador cego

| Lado | Amostra humana ($n$) | Concordância no gabarito (%) | Concordância em aproveitável (%) | Diferença média na nota de distratores | Observações |
|---|---:|---:|---:|---:|---|
| A | | | | | |
| B1 | | | | | |
| B2 | | | | | |

---

## Regra de aceite para pull request

Um PR que altere `skills/gerar-questoes/`, prompts de geração ou regras do revisor interno só pode ser aprovado se cumprir **todas** as condições abaixo comparando o **B2 candidato** ao **B2 atual**:

1. **Trava inegociável de gabarito:** a taxa de gabarito correto **não pode piorar** ($\Delta \text{Taxa\_gabarito} \ge 0$), e não pode haver nenhuma questão marcada como aproveitável com erro factual confirmado na revisão humana.
2. **Sem regressão de defeitos:** a taxa de questões com defeito (`Taxa_com_defeito`) não pode aumentar.
3. **Ganho líquido mensurável em pelo menos um critério principal** (sem regressão relevante nos demais):
   - Taxa de questão aproveitável sobe ao menos **+5 pontos percentuais**, OU
   - Nota média das alternativas erradas sobe ao menos **+0,30 ponto** (escala 1 a 5), OU
   - Acerto de nível sobe ao menos **+10 pontos percentuais**, OU
   - Custo em reais por questão aproveitável cai ao menos **20%** mantendo taxa de gabarito, taxa aproveitável e nota de distratores no mínimo empatadas com o B2 atual.
4. **Teto de custo:** mudanças que melhorem qualidade não podem aumentar o custo em reais por questão aproveitável em mais de **25%**, salvo justificativa explícita aprovada na revisão do PR.
5. **Evidência anexada:** a pasta `placar/execucoes/AAAA-MM-DD/` correspondente à execução do PR deve acompanhar o pull request (respeitando a regra de não versionar questões de provas ou textos de apostilas de terceiros).

---

## Onde guardar entradas, saídas e resultados

Cada rodada do placar gera uma pasta datada em `placar/execucoes/AAAA-MM-DD/` (se houver mais de uma no mesmo dia, usar sufixo `AAAA-MM-DD-02`).

```text
placar/execucoes/AAAA-MM-DD/
  manifesto.json          # Versoes de skills/modelos, cotacao BRL/USD, hashes SHA-256 das entradas
  entradas/               # Recortes locais e referencias (nao versionar apostila/provas oficiais)
  saidas/
    b1_uso_cli.json       # Saidas agregadas de --output-format json (tokens, custo, latencia)
    b2_uso_cli.json       # Idem para todas as etapas do B2
    validacao.json        # Resultado de skills/validar.py por ID
    classificacao.json    # Saida de classificar-conteudo por ID
    avaliacao_cega.json   # Respostas e notas do avaliador cego (por ID opaco e depois mapeado)
    revisao_humana.json   # Amostra conferida por pessoa
  metricas.json           # Todas as metricas e formulas calculadas em formato legivel por maquina
  resumo.md               # As 4 tabelas preenchidas, analise curta e veredito de aceite
```

### Regra de privacidade e direitos autorais no git

Conforme `AGENTS.md` (seção 0), o repositório não distribui provas, questões oficiais nem textos de apostilas de terceiros. Por isso:

- **Fica no git:** `manifesto.json` (com hashes SHA-256), contagens, `b1_uso_cli.json` e `b2_uso_cli.json` (métricas de tokens e custo sem o texto completo de terceiros), `validacao.json`, `classificacao.json`, notas e veredictos de `avaliacao_cega.json` e `revisao_humana.json`, `metricas.json` e `resumo.md`.
- **Fica só na máquina local (fora do git):** o texto das questões reais do Lado A, o PDF ou texto literal da apostila oficial usada em `entradas/` e eventuais transcrições brutas.
