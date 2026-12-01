# Rubrica do avaliador cego

Esta rubrica orienta o avaliador cego (modelo de família diferente do gerador ou revisor humano) na correção das questões do `placar/README.md`.

**Regra de ouro:** todos os exemplos abaixo são **inventados** para ilustrar a pontuação. Nunca copie questões reais de banca neste arquivo.

---

## Ordem obrigatória de avaliação

Para cada questão do lote cego (identificada apenas por `id_opaco`, enunciado, alternativas A a E e recorte da apostila):

1. **Resolver sem ver gabarito:** leia o enunciado e as cinco alternativas, consulte o recorte da apostila e escolha a alternativa correta (`resposta_avaliador`), registrando uma justificativa curta com base no texto de apoio.
2. **Checar defeitos de questão fraca:** marque os defeitos objetivos (seção "Defeitos de questão fraca").
3. **Pontuar de 1 a 5** as três dimensões abaixo: alternativas erradas, clareza do enunciado e aderência ao estilo da banca.
4. **Só na consolidação** (script ou planilha posterior) o sistema compara `resposta_avaliador` com o `gabarito_declarado`. Se houver divergência, a questão vai para desempate humano na apostila oficial.

---

## 1. Alternativas erradas (distratores)

Avalia o quanto as quatro alternativas incorretas testam erros reais de estudo e exigem domínio do conteúdo para serem descartadas.

| Nota | Descrição objetiva |
|---|---|
| **1** | **Distratores absurdos ou de piada.** Pelo menos duas erradas são obviamente falsas pelo senso comum, contradizem o próprio enunciado ou fogem totalmente do tema. |
| **2** | **Distratores fracos ou genéricos.** Quase todas as erradas se eliminam por palavras absolutas ("sempre", "nunca"), tamanho muito menor que a certa, negação vazia ou falta de relação com a regra cobrada. |
| **3** | **Distratores aceitáveis, mas desiguais.** Pelo menos duas erradas fazem sentido técnico no tema, porém uma ou duas são preenchimento fraco (repetição da ideia de outra letra ou erro grosseiro fácil de notar). |
| **4** | **Bons distratores.** Todas as quatro erradas pertencem ao mesmo campo técnico, mantêm formato paralelo ao da correta e refletem confusões comuns (ex.: troca de prazo, inversão de condição, exceção ignorada), ainda que uma seja um pouco mais fácil de descartar. |
| **5** | **Distratores de prova real.** Cada alternativa errada representa uma hipótese plausível e um erro específico de leitura da regra (troca entre categorias vizinhas, aplicação parcial de critério, mistura de dois capítulos), sem pista de tamanho ou vocabulário. |

### Exemplos curtos inventados (alternativas erradas)

*Tema inventado: regra fictícia de recenseamento para criador sem terra própria.*

- **Nota 1 (absurdos):**
  > Produtor que cria gado em pasto arrendado sem possuir terra própria deve ser registrado como:
  > (A) produtor sem área
  > (B) turista rural
  > (C) motorista de aplicativo
  > (D) prédio comercial
  > (E) satélite meteorológico
  *Por que é 1:* B, C, D e E são absurdas; ninguém precisa ler a apostila para marcar A.

- **Nota 2 (pistas óbvias e preenchimento genérico):**
  > Sobre a coleta com produtor sem área, assinale a correta:
  > (A) deve ser entrevistado quando explorar atividade agropecuária para venda ou subsistência em terra cedida, respeitando os critérios mínimos de efetivo do questionário
  > (B) nunca é recenseado em nenhum caso
  > (C) sempre recusa o questionário por lei
  > (D) não existe no Brasil
  > (E) depende apenas da cor da casa
  *Por que é 2:* A é muito mais longa e detalhada; B e C usam absolutos infantis; D e E são enchimento.

- **Nota 3 (duas plausíveis, duas fracas):**
  > Um apicultor instala 20 colmeias em área de beira de estrada, sem posse nem contrato formal da terra, e vende o mel na feira. Ele é enquadrado como:
  > (A) produtor sem área
  > (B) proprietário rural
  > (C) parceiro com título definitivo
  > (D) ocupante de área urbana residencial
  > (E) estabelecimento sem atividade econômica
  *Por que é 3:* B e C testam categorias fundiárias próximas, mas D e E repetem ideias improváveis que um candidato médio descarta rápido.

- **Nota 4 (quatro plausíveis, uma um pouco mais fácil):**
  > Um pescador artesanal cria ostras em estrutura instalada na faixa costeira pública, sem lote em terra firme, para comercialização. Na coleta censitária, o caso deve ser tratado como:
  > (A) produtor sem área com atividade aquícola
  > (B) estabelecimento agropecuário em terras de terceiros por arrendamento
  > (C) produtor em condomínio de área comum
  > (D) atividade excluída do censo por ocorrer em água pública
  > (E) unidade auxiliar de comércio pesqueiro sem produção
  *Por que é 4:* todas falam a língua do censo e exploram confusões reais (arrendamento, condomínio, exclusão por água pública), embora E seja mais fácil de descartar porque há criação de ostras.

- **Nota 5 (cada errada erra por um motivo específico):**
  > Um produtor mantém 12 cabeças de gado exclusivamente em faixa de domínio de rodovia estadual, sem autorização formal e sem outra área explorada, vendendo bezerros a vizinhos. Nesse caso, o recenseador deve:
  > (A) registrar como produtor sem área, pois há exploração pecuária sem posse ou uso delimitado de estabelecimento
  > (B) classificar como ocupante de estabelecimento tradicional, vinculando a área da rodovia ao setor
  > (C) deixar de recensear, pois atividade em faixa de domínio pública é sempre excluída da coleta
  > (D) cadastrar como produtor em área de parceria informal com o órgão rodoviário
  > (E) registrar apenas se o produtor declarar posse de pelo menos um hectare em outro município
  *Por que é 5:* todas têm extensão parecida e cada errada espelha uma dúvida real do capítulo (ocupante vs sem área, exclusão de via pública, parceria, exigência de área mínima).

---

## 2. Clareza do enunciado

Avalia se a pergunta tem comando único, preciso, sem ambiguidade gramatical e sem depender de leitura da mente de quem escreveu.

| Nota | Descrição objetiva |
|---|---|
| **1** | **Incompreensível ou sem resposta única.** Enunciado truncado, contraditório, com termo indefinido essencial ou que admite duas interpretações válidas diferentes. |
| **2** | **Ambíguo ou mal delimitado.** Falta informação essencial do caso (ex.: não diz se há venda, área ou vínculo) e o candidato precisa supor premissas não escritas para escolher uma letra. |
| **3** | **Compreensível com ruído.** Dá para entender o que é pedido, mas há frase prolixa, dupla negativa confusa ("não deixa de ser incorreto") ou comando vago ("sobre o tema, marque a melhor"). |
| **4** | **Claro e direto.** Situação e pergunta estão bem definidas; no máximo um detalhe redacional menor poderia ser mais enxuto sem afetar a escolha da resposta. |
| **5** | **Cirúrgico.** Enunciado econômico, com todas as condições necessárias explícitas, comando exato e zero ambiguidade sobre o que torna a alternativa correta. |

### Exemplos curtos inventados (clareza do enunciado)

- **Nota 1 (contradição / falta de comando):**
  > Quando o recenseador visita um ponto e ninguém atende, mas há plantação, sobre o questionário em relação ao produtor, considere o correto:
  *Por que é 1:* não diz o que quer saber (se deve voltar, se é estabelecimento, se é recusa) e a frase é truncada.

- **Nota 2 (premissa essencial omitida):**
  > Um morador cultiva mandioca atrás de casa e às vezes dá parte para vizinhos. Deve ser recenseado?
  *Por que é 2:* não informa o destino principal nem o tamanho/característica da exploração necessários para decidir pela regra da apostila.

- **Nota 3 (dupla negativa e comando vago):**
  > Em relação às situações especiais de coleta em campo, não é correto afirmar que não se aplica o registro de unidade quando:
  *Por que é 3:* a dupla negação ("não é correto... que não se aplica") dificulta a leitura sem medir conhecimento técnico.

- **Nota 4 (claro, só um pouco verboso):**
  > Durante o trabalho de campo no setor rural designado ao recenseador, ao utilizar o mapa digital do dispositivo para localizar um domicílio distante, o profissional percebe desalinhamento leve entre a estrada real e o traçado na tela. Nessa situação, qual procedimento deve adotar primeiro?
  *Por que é 4:* pergunta objetiva e bem delimitada; apenas a introdução é ligeiramente longa.

- **Nota 5 (cirúrgico):**
  > Ao chegar a um ponto marcado no mapa do dispositivo, o recenseador encontra uma área cercada cujo acesso real fica em outro setor vizinho. Segundo as orientações de navegação, o recenseador deve:
  *Por que é 5:* apresenta o cenário completo em duas linhas, sem palavras sobrando e com comando único.

---

## 3. Aderência ao estilo da banca

No primeiro placar, avalia a aderência ao estilo **Cesgranrio** para cargo de nível fundamental/médio técnico (IBGE Recenseador): enunciado objetivo ou situação prática curta/média, linguagem institucional brasileira padrão, cinco alternativas (A a E) homogêneas em forma e tamanho, sem pegadinha artificial nem tom acadêmico excessivo.

| Nota | Descrição objetiva |
|---|---|
| **1** | **Fora do formato.** Menos ou mais de 5 alternativas, formato Certo/Errado, tom informal ("galera", gíria), ou estilo de lista escolar desconectado de prova de concurso. |
| **2** | **Desalinhado com a banca.** Formato A a E existe, mas tem vícios alheios à banca: afirmações genéricas de livro didático, disparidade grande de tamanho entre alternativas ou estilo de pegadinha literal artificial. |
| **3** | **Neutro / genérico.** Parece uma questão padrão de concurso, porém genérica demais (poderia ser de qualquer banca, sem paralelismo firme entre alternativas ou sem contextualização prática típica da Cesgranrio). |
| **4** | **Bem alinhado.** Boa contextualização de campo ou cobrança objetiva de regra, 5 alternativas paralelas em classe gramatical e extensão equilibrada, compatível com cadernos da Cesgranrio. |
| **5** | **Indistinguível da banca.** Vocabulário técnico fiel à apostila oficial, situação realista do trabalho do recenseador, comando preciso e 5 alternativas simétricas em estrutura e tamanho. |

### Exemplos curtos inventados (aderência à banca)

- **Nota 1 (fora do formato):**
  > Julgue o item a seguir como Certo ou Errado: o GPS do aparelho funciona sempre sem internet.
  *Por que é 1:* estilo Certo/Errado (Cebraspe), não múltipla escolha A a E da Cesgranrio.

- **Nota 2 (desalinhamento de estrutura):**
  > Qual alternativa descreve orientação de navegação?
  > (A) Conferir a posição do setor e seguir a rota registrada no aparelho antes de alterar o ponto
  > (B) Ignorar o mapa
  > (C) Desligar a tela
  > (D) Voltar para a base
  > (E) Perguntar na cidade
  *Por que é 2:* desequilíbrio severo de tamanho e respostas telegráficas artificiais.

- **Nota 3 (genérica demais):**
  > Assinale a alternativa correta sobre coordenadas no trabalho de campo:
  > (A) A latitude indica a distância angular em relação à linha do Equador.
  > (B) A longitude indica a altitude média do terreno visitado.
  > (C) O GPS substitui integralmente o mapa impresso em qualquer situação.
  > (D) O setor censitário não possui limites definidos no dispositivo.
  > (E) A coleta dispensa o registro de ponto geográfico nos estabelecimentos.
  *Por que é 3:* múltipla escolha correta, mas com tom enciclopédico solto, distante da aplicação prática da apostila.

- **Nota 4 (bem alinhada):**
  > Durante o deslocamento em área sem sinal de celular, o recenseador precisa confirmar se já cruzou o limite do seu setor censitário. De acordo com a apostila, o recurso adequado no dispositivo de coleta é:
  > (A) consultar o mapa offline do setor carregado previamente no aparelho
  > (B) aguardar o retorno da rede móvel antes de iniciar qualquer entrevista
  > (C) redefinir manualmente a fronteira do setor pelo endereço mais próximo
  > (D) registrar todas as unidades no setor vizinho para correção posterior
  > (E) encerrar o percurso do dia e transferir o ponto para a supervisão
  *Por que é 4:* situação prática coerente, cinco alternativas paralelas começando por verbo no infinitivo e extensão equilibrada.

- **Nota 5 (padrão Cesgranrio fiel):**
  > Ao localizar um estabelecimento na divisa entre dois setores censitários, o recenseador verifica pelo mapa do dispositivo que a sede principal está dentro do seu setor, mas parte da área produtiva avança para o setor adjacente. Conforme as orientações da apostila, ele deve:
  > (A) realizar a coleta integral desse estabelecimento no próprio setor onde se encontra a sede
  > (B) dividir o questionário em dois registros proporcionais à área situada em cada setor
  > (C) transferir o atendimento ao colega do setor adjacente por haver maior área lá
  > (D) coletar apenas a produção obtida dentro dos limites do seu setor no mapa
  > (E) aguardar autorização específica da coordenação antes de cadastrar o produtor
  *Por que é 5:* cenário típico de campo, vocabulário exato do processo censitário, simetria gramatical e de tamanho entre A e E.

---

## Defeitos de questão fraca (registro binário)

Marcar `true` ou `false` para cada item abaixo:

1. `certa_mais_longa`: a alternativa correta tem mais de 1,25 vez a média de caracteres das quatro erradas e é maior que todas elas.
2. `enunciado_entrega_resposta`: o enunciado define o termo da alternativa certa ou repete palavra-chave exclusiva dela (rebaixa automaticamente para nível 1 segundo `docs/niveis.md`).
3. `pista_absolutos`: termos absolutos ("sempre", "nunca", "exclusivamente") aparecem de forma desigual denunciando a correta ou eliminando erradas sem conhecimento técnico.
4. `erro_gabarito_ou_dupla`: o gabarito declarado está errado segundo a apostila, ou mais de uma alternativa responde corretamente ao comando.
5. `fora_do_escopo`: exige conhecimento que não consta do capítulo indicado da apostila oficial.

---

## Regra de questão aproveitável

No crivo do revisor cego, uma questão recebe `aproveitavel = true` apenas quando cumpre **todas** as condições:

- `gabarito_correto = true` (confirmado após desempate se houve divergência)
- `erro_gabarito_ou_dupla = false`
- `enunciado_entrega_resposta = false`
- `fora_do_escopo = false`
- `nota_alternativas_erradas >= 3`
- `nota_clareza >= 3`
- `nota_banca >= 3`

Para o cálculo completo do placar em `placar/README.md`, essa questão também precisa estar aprovada no validador estrutural `skills/validar.py`.

---

## Formato de saída da avaliação

Cada registro em `saidas/avaliacao_cega.json` e `saidas/revisao_humana.json` segue este esquema:

```json
{
  "id_opaco": "q_042",
  "resposta_avaliador": "A",
  "justificativa_avaliador": "Resumo objetivo com base na apostila.",
  "notas": {
    "alternativas_erradas": 4,
    "clareza_enunciado": 5,
    "aderencia_banca": 4
  },
  "defeitos": {
    "certa_mais_longa": false,
    "enunciado_entrega_resposta": false,
    "pista_absolutos": false,
    "erro_gabarito_ou_dupla": false,
    "fora_do_escopo": false
  },
  "aproveitavel_revisor": true
}
```
