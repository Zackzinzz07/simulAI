# Pesquisa inicial (01/12/2026)

> Feita por um agente Claude (Opus) lendo o código herdado do banco de questões pessoal que deu origem ao simulAI e pesquisando no GitHub. Os `arquivo:linha` se referem ao código daquela data e podem ter mudado.

Li o código, mas não consegui consultar o banco: a consulta via `psql` pedia aprovação, e esta sessão não aceita interação. Por isso os números do enunciado (1.869 temas, 2.311 questões sem `conteudo_id`, 427/2412 e 61/1293 gabaritos errados) entram aqui como você mediu, e a causa de cada um vem do código. Onde a conclusão é inferência, eu digo isso e deixo a consulta SQL para conferir.

Os links e licenças da parte B foram conferidos por um subagente, que leu a API do GitHub, a do Hugging Face, o CTAN, o CRAN e o PyPI em 01/12/2026. O `gh` dele estava bloqueado, então ele usou a API pública. Nenhum arquivo foi editado.

---


## A) Diagnóstico da causa de cada problema

### 1. Taxonomia fragmentada

**Causa:** cada fonte grava o rótulo da própria navegação, e nenhuma camada traduz esses rótulos para um vocabulário único.

- **PCI.** `scrapers/pci/coletor_v2.py:85-86` grava `"categoria": categoria` (o slug da categoria do PCI, por exemplo `portugues`) e `"tema": tema_slug` (o slug da URL). O parser pega esse slug direto do `href` em `scrapers/pci/parser.py:61,76`. Os nomes `concordancia-verbal`, `gramatica-concordancia-verbal` e afins são os slugs do próprio PCI, que já é fragmentado lá.
- **QConcursos.** `scrapers/qc/parser.py:126-127` grava `categoria = trilha[1]` e `tema = trilha[2]`, o texto livre da trilha do QC. Daí vem "Concordância verbal, Concordância nominal".
- **Importador de PDF.** `scripts/importar_provas_pdf.py:263,277-279` grava uma terceira variação, a partir de `resolver_materia_questao`.
- **`conteudos` só espelha `categoria`.** `migrations/migration_004.py:136-159` cria um conteúdo por par (matéria, categoria). O backfill (`:162-182`) casa por igualdade exata de string. Em tempo de inserção, `db.py:195-251` (`resolver_conteudo_id`) cria conteúdo novo para qualquer categoria inédita (`db.py:242-248`), ou seja, aumenta a fragmentação em vez de reduzir.
  - **Inferência, a conferir:** como a `categoria` do PCI é a categoria do site, o PCI deve ter um `conteudo_id` por categoria (por exemplo, um único "portugues" para todas as questões de Português). Nesse caso o `conteudo_id` não serve para tópico no PCI. Consulta para conferir: `SELECT c.nome, count(*) FROM questoes q JOIN conteudos c ON c.id=q.conteudo_id WHERE q.fonte='pci' GROUP BY 1 ORDER BY 2 DESC LIMIT 20;`
- **2.311 questões sem `conteudo_id`.** `db.py:278-279` só resolve o conteúdo se vier `categoria`, e o backfill exige que ela esteja preenchida (`migration_004.py:140`). Questão sem categoria fica com NULL para sempre.
- **A normalização só existe no nível de matéria.** `taxonomia.py:70-82` tem um dicionário de sinônimos fixo no código, e `normalizar()` (`:89-99`) atua só em nome de matéria. Não há nada equivalente para conteúdo ou tema.
- **Por isso cada edital precisa de mapa manual.** `configuracoes_editais/ibge_recenseador_conteudo_programatico.yaml:29-111` (`temas_pci`) liga cada slug do PCI a um item do edital. Esse trabalho é refeito por edital porque não existe conteúdo canônico intermediário. O exportador consome isso em `scripts/exportar_questoes_edital.py:240-245`.
- **Por que o classificador por palavras erra com itens curtos** (`exportar_questoes_edital.py:166-185`):
  - Tokens com menos de 3 letras são descartados (`:153`), e não há radicalização: "concordância" não casa com "concorda".
  - A lista de palavras vazias (`:138-144`) inclui `dados`, `sistema`, `sistemas`, `gestao`, `lei`, `conceito`, `nocoes`. Um item como "Banco de Dados" fica só com "banco".
  - O limiar fixo `nota_melhor >= 3` (`:185`) favorece itens longos, que têm mais palavras para pontuar.
- **Heurística que inventa, mas não está em uso.** `conteudo_mapper.py:93-95` devolve a primeira categoria com confiança 0,3 quando não acha nada, o contrário do guardrail "na dúvida, não inventa". Pelo grep, `sugerir_categoria` só é chamada dentro do próprio arquivo, então é código morto que dá para remover.

### 2. Confiabilidade do gabarito

**Causa:** o esquema não tem onde guardar procedência nem verificação, e a auditoria corrige o vínculo com o edital, não a questão.

- **O esquema só tem `gabarito TEXT` e `fonte TEXT`** (`db.py:54,60`). Não registra quem afirmou o gabarito, se é oficial ou definitivo, se foi anulada, nem se alguém conferiu.
- **A única medida de confiança é uma ordem fixa por fonte** no sorteio (`db.py:323-329`): Cebraspe, depois QC, depois PCI. Ela só decide entre duplicatas exatas.
- **A auditoria fica num JSON e só remove o vínculo com o edital.**
  - `scripts/consolidar_auditoria_ibge.py:30,49-52` marca `gabarito_errado` e grava em `provas_pdf/ibge_treino/auditoria/ajustes.json` (`:63-67`).
  - `scripts/importar_vinculos_ibge.py:250-257` só apaga a linha em `questoes_edital`.
  - Resultado: a questão com gabarito errado continua em `questoes` e volta em qualquer simulado montado por `db._sortear` (`db.py:362-399`), que não filtra nada disso.
- **Dedupe só exato.** `content_hash` é MD5 de enunciado e alternativas normalizados (`db.py:178-185`). A mesma questão vinda do PCI e do QC com uma vírgula de diferença vira duas linhas, e o confronto de gabaritos entre fontes, que seria um sinal barato de erro, nunca acontece.

### 3. Questões com figura ou tabela descartadas

- **A extração é só de texto.** `scrapers/consulplan/parser.py:242-261` chama `pdftotext` e `pdfimages` por `subprocess`. Isso também viola a regra de "parser puro, sem I/O" do CLAUDE.md, seção 1.2.
- **A figura é detectada por regex sobre o enunciado** (`FIGURA`, `PRECISA_ANEXO` em `consulplan/parser.py:24-37`) e vira um flag `imagem` (`:366,375`).
- **O importador descarta a questão marcada** (`scripts/importar_provas_pdf.py:235-240`) e grava `imagens: []` (`:287-288`).
- **Na consulta, uma regex exclui questões que citam texto ausente** (`db._SEM_TEXTO_AUSENTE`, `db.py:346-359`): correto como guarda, mas também esconde as que dependem de figura.
- **O exportador por edital ignora `imagens_urls`.** `escrever_pdf` (`exportar_questoes_edital.py:532-544`) não tem nenhum flowable de imagem.
- **O único lugar que mostra imagem baixa da URL original na hora de gerar o PDF** (`simulados/gerar_simulado.py:120-135`). Depende do site de terceiros estar no ar e redistribui imagem alheia.

### 4. Configuração presa ao dono

- **`PROVAS` fixo no código** (`exportar_questoes_edital.py:102-136`), com casos especiais de Cristalina espalhados (`:55-82`, `:200-229`, `:254-258`) e caminhos fixos (`:53`, `:134`, `:256`).
- **Caminho de fonte de sistema** (`:392`, `/usr/share/fonts/truetype/dejavu/`).
- **`scripts/exportar_ibge_drive.py:38-63`** tem pastas e a lista de provas anteriores fixas no código.
- **Dados fora do repositório.** `provas_pdf` aponta para `um disco externo`: o bloqueio do `ls` revelou esse caminho, e `scripts/importar_lote_cebraspe.py:6` o cita. `RELATORIO_TECNICO_SIMULADOS_MULTIBANCA.md:6,187` tem caminhos absolutos da máquina do autor.
- **Postgres obrigatório.**
  - `config.py:9-14` tem credencial padrão `postgres:postgres`.
  - `db.py:7,148` usa só `psycopg2`.
  - O SQL é específico do Postgres: `DISTINCT ON`, `~*`, `\m`/`\M`, `JSONB`, `ANY(%s)` (`db.py:323-359`).
  - `conectar()` roda migrations em toda conexão nova (`db.py:155-163`). Quem só quer ler os dados precisa de um Postgres com permissão de DDL.
- **Perfil de navegador logado e dependência obrigatória da Anthropic.** Há perfil logado dentro do projeto (`scraper_qc.py:19,35`; `scrapers/aocp/automacao.py:23`), e o `anthropic` é dependência obrigatória em `requirements.txt` (usado só em `scripts/mapear_conteudo_edital.py`).

### 5. Coleta

- **QConcursos.** Usa login persistente e navegador visível para passar pelo Cloudflare (`scraper_qc.py:21-23`: "O Cloudflare do QC bloqueia navegador invisível"). Num repositório público isso é, na prática, uma ferramenta para driblar a proteção de uma plataforma paga. Os termos do QC não puderam ser lidos (veja a seção F).
- **PCI.** O coletor quebra a separação de camadas: a automação chama `db.salvar_questao` direto (`coletor_v2.py:9-11,65`). O `robots.txt` do PCI, lido pelo subagente, bloqueia URLs com `.pdf` e `.php`. Isso reforça não baixar PDF pelo PCI, além do CAPTCHA.
- **Cebraspe.** É o modelo a seguir: API e CDN abertas, `robots.txt` sem restrição, conforme a doc do próprio coletor (`scrapers/cebraspe/coletor.py:6-10`). FGV, IBFC, Avalia e Cesgranrio devem ganhar coletores no mesmo padrão. Não conferi o `robots.txt` delas.

---

## B) O que dá para aproveitar

As licenças foram conferidas na fonte, salvo quando marcado. Esforço: P = horas a 1 dia, M = alguns dias, G = 1 semana ou mais.

### Extração de PDF com figura, tabela e layout (problema 3)

| Item | Licença (código / pesos) | O que resolve aqui | Esf. | Risco |
|---|---|---|---|---|
| [Docling](https://github.com/docling-project/docling) | MIT / pesos cdla-permissive-2.0 e apache-2.0 | Layout, ordem de leitura em duas colunas, tabela estruturada, figura com bbox, saída em JSON. **Recomendado como motor principal.** | M | Lento em CPU |
| [pdfplumber](https://github.com/jsvine/pdfplumber) | MIT (já é dependência) | Recortar a figura pela bbox (`page.crop().to_image()`) e regras finas por banca | P | Sem OCR |
| [olmOCR](https://github.com/allenai/olmocr) | Apache-2.0 / apache-2.0 (base Qwen2.5-VL) | Prova escaneada (anos 2000) | M/G | Precisa de GPU |
| [marker](https://github.com/datalab-to/marker) | Apache-2.0 / **Open RAIL-M modificada** (restrição comercial acima de US$5M) | Alternativa boa | M | Pesos restringem quem fizer fork comercial |
| [MinerU](https://github.com/opendatalab/MinerU) | Apache-2.0 **com termos adicionais** / modelo 2.5 **AGPL-3.0** | Fórmulas | M | Licenças não padrão. Evitar como dependência obrigatória |
| [pymupdf4llm](https://github.com/pymupdf/pymupdf4llm) | **AGPL-3.0** | Rápido | P | AGPL contamina a API web. Evitar |
| [Nougat](https://github.com/facebookresearch/nougat) | MIT / pesos **cc-by-nc-4.0** | Nada que o Docling não faça | | Não comercial e parado |

### Taxonomia e deduplicação (problema 1)

| Item | Licença | O que resolve | Esf. | Risco |
|---|---|---|---|---|
| [sentence-transformers](https://github.com/huggingface/sentence-transformers) | Apache-2.0 | Embeddings de rótulos e de enunciados | P | |
| [intfloat/multilingual-e5-large](https://huggingface.co/intfloat/multilingual-e5-large) | MIT | Bom em português | P | Exige os prefixos `query:` e `passage:` |
| [BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3) | MIT | Textos longos (enunciado com texto-base) | P | Cerca de 2 GB |
| [paraphrase-multilingual-mpnet-base-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-mpnet-base-v2) | Apache-2.0 | Opção leve para CPU, padrão para colaboradores | P | Qualidade menor |
| [pgvector](https://github.com/pgvector/pgvector) | O texto do LICENSE é estilo PostgreSQL License, mas a API diz NOASSERTION (nome da licença inferido, não conferido formalmente) | kNN dentro do Postgres que você já usa | P | Extensão no servidor |
| [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz) | MIT | Primeira passada lexical em rótulos e quase-duplicatas | P | |
| [BERTopic](https://github.com/MaartenGr/BERTopic) + [hdbscan](https://github.com/scikit-learn-contrib/hdbscan) | MIT / BSD-3 | Sugerir clusters de temas órfãos | M | Gera tópicos que não seguem o edital. Usar só como sugestão |
| [bncc-dev/bncc-dados](https://github.com/bncc-dev/bncc-dados) | MIT | Referência para Português e Matemática | P | Projeto novo e pequeno, BNCC é educação básica |
| [dedupe](https://github.com/dedupeio/dedupe) | MIT | Ligação de registros | M | Pouco ativo, dispensável |

O subagente não achou taxonomia aberta de matérias de concurso. A sua seria a primeira.

### Confiança, procedência e dificuldade (problema 2)

| Item | Licença | O que resolve | Esf. | Risco |
|---|---|---|---|---|
| [W3C PROV-O](https://www.w3.org/TR/prov-o/) | Recomendação W3C | Vocabulário entidade, atividade e agente para modelar as colunas de procedência (sem RDF) | P | |
| [crowd-kit](https://github.com/Toloka/crowd-kit) | Apache-2.0 (LICENSE lido, a API diz NOASSERTION) | Dawid-Skene e MACE para consolidar veredictos de vários agentes e fontes sobre o gabarito | P/M | Pouco ativo |
| [py-irt](https://github.com/nd-ball/py-irt) | MIT | TRI 1PL, 2PL e 4PL | M | Precisa de respostas de usuários, que não existem ainda |
| [catsim](https://github.com/douglasrizzo/catsim) | BSD-3 | Simulado adaptativo, depois da TRI | M | |
| [girth](https://github.com/eribean/girth) | MIT | TRI clássica | | Parado desde 2022 |

### Geração de PDF de prova

| Item | Licença | O que resolve | Esf. | Risco |
|---|---|---|---|---|
| ReportLab (atual) | BSD | Já funciona | | Verboso, estilos por banca em código Python |
| [Typst](https://github.com/typst/typst) + [mcx](https://typst.app/universe/package/mcx) e [scrutinize](https://typst.app/universe/package/scrutinize) | Apache-2.0 / MIT | Estilo de banca como template versionado alimentado por JSON, mais fácil de contribuir que Python | M | Ecossistema novo, pacotes de um autor só |
| [WeasyPrint](https://github.com/Kozea/WeasyPrint) | BSD-3 | Reaproveita o HTML/CSS do `web/` | P/M | Paginação em duas colunas dá trabalho |
| [LaTeX exam](https://ctan.org/pkg/exam) | LPPL 1.3 | Padrão acadêmico | M | Toolchain TeX pesado |
| [auto-multiple-choice](https://www.auto-multiple-choice.net/) | GPLv2+ | Prova e correção de folha de resposta | M | Usar só como ferramenta externa |
| [R/exams](https://cran.r-project.org/package=exams) | GPL-2/3 | Exporta para Moodle e QTI | G | Exige R |

### Repetição espaçada

| Item | Licença | Esf. | Observação |
|---|---|---|---|
| [py-fsrs](https://github.com/open-spaced-repetition/py-fsrs) | MIT | P | Agendador no backend |
| [ts-fsrs](https://github.com/open-spaced-repetition/ts-fsrs) | MIT | P | Agendador no `web/` |
| [fsrs4anki](https://github.com/open-spaced-repetition/fsrs4anki) | MIT | P | Referência e otimizador |
| [genanki](https://github.com/kerrickstaley/genanki) | MIT | P | Exporta `.apkg`. Pouco ativo (último push 2024-12) |

### Tarefas para agentes

| Item | Licença | Esf. | Uso aqui |
|---|---|---|---|
| [Pydantic](https://github.com/pydantic/pydantic) | MIT | P | Modelo `Questao` como contrato, exporta JSON Schema. Encaixa na camada "Modelos" do CLAUDE.md |
| [Instructor](https://github.com/567-labs/instructor) | MIT | P | Saída validada com retry, para quem rodar via API |
| [AGENTS.md](https://github.com/agentsmd/agents.md) | MIT | P | Instruções comuns a Codex, Gemini e Claude, derivadas do CLAUDE.md |
| [Agent Skills (SKILL.md)](https://github.com/agentskills/agentskills) | Apache-2.0 | P | Uma skill por tarefa (especificação não aberta pelo subagente) |
| [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) | MIT | M | Servidor MCP `buscar_questoes`, `montar_simulado`, `registrar_verificacao` |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli) | Apache-2.0 | P | Formato de extensão não conferido |
| [Outlines](https://github.com/dottxt-ai/outlines) | Apache-2.0 | M | Só com modelo local |
| [Guardrails](https://github.com/guardrails-ai/guardrails) | Apache-2.0 | M | Sobreposto ao Pydantic, dispensável |

### Datasets brasileiros

| Item | Licença | Uso possível | Esf. |
|---|---|---|---|
| [maritaca-ai/enem](https://huggingface.co/datasets/maritaca-ai/enem) | apache-2.0 (tag do dataset) | ENEM 2022 a 2024. Referência de esquema (descrição textual de imagem) | P |
| [Alvorada-bench](https://huggingface.co/datasets/HenriqueGodoy/Alvorada-bench) | MIT, declarado pelo autor | Vestibulares 1981 a 2025 | P |
| [Dataset ENEM da UFCG (Zenodo)](https://zenodo.org/records/8301716) | MIT | ENEM 2010 a 2022, com scripts de extração dos PDFs do INEP | P |
| [enem-api](https://github.com/yunger7/enem-api) | **GPL-2.0** | Consumir via API, sem copiar código | P |
| [eduagarcia/oab_exams](https://huggingface.co/datasets/eduagarcia/oab_exams), [enem_challenge](https://huggingface.co/datasets/eduagarcia/enem_challenge), [BLUEX](https://huggingface.co/datasets/portuguese-benchmark-datasets/BLUEX) | **sem licença declarada** | Não redistribuir. Servem como benchmark local | |

Nenhum dataset amplo e licenciado de **concursos** foi encontrado. Três candidatos aparecem só em busca e não foram conferidos: `adalberto-temp/law_sft`, `mateus-hamade/multiple-choice-questions` e `celsowm/enunciados_pge_rj`.

---

## C) Taxonomia canônica

### Modelo

A fonte de verdade fica em YAML versionado no repositório, por exemplo `taxonomia/lingua_portuguesa.yaml`, revisável por pull request. O banco é carregado a partir dele.

```yaml
materia: lingua-portuguesa
nome: Língua Portuguesa
conteudos:
  - slug: concordancia
    nome: Concordância
    subtopicos:
      - {slug: concordancia-verbal, nome: Concordância verbal}
      - {slug: concordancia-nominal, nome: Concordância nominal}
    aliases:   # rótulos de fonte que significam ESTE nó
      - {fonte: pci_tema, texto: concordancia-verbal-e-nominal}
      - {fonte: pci_tema, texto: gramatica-concordancia}
      - {fonte: pci_tema, texto: sintaxe-concordancia}
      - {fonte: qc_trilha, texto: "Concordância verbal, Concordância nominal"}
```

Tabelas novas. As colunas antigas ficam até a migração terminar, como `migration_004` já prevê:

- `taxo_no(id, slug UNIQUE, nome, materia_slug, parent_id, nivel 1|2|3, status ativo|obsoleto, substituido_por)`
- `taxo_alias(id, fonte, texto_original, texto_norm, no_id, metodo exato|lexical|embedding|agente|humano, score, revisado_por, status proposto|aceito|rejeitado)` com `UNIQUE(fonte, texto_norm)`
- `questao_taxo(questao_id, no_id, papel principal|secundario, metodo, confianca, criado_em)`. É muitos-para-muitos, porque uma questão pode cobrir concordância e regência.
- `edital_item(id, edital_slug, cargo, materia_edital, rotulo "VI", texto_literal)`, lido do `*_conteudo_programatico.yaml`, que fica como está: cópia literal do edital.
- `edital_item_no(edital_item_id, no_id, cobertura total|parcial, metodo, revisado_por)`

Com isso, um edital passa a apontar para nós canônicos uma única vez por item ("VI - Concordância nominal e verbal" aponta para `concordancia`, que inclui os filhos). Os `temas_pci` de `ibge_recenseador_conteudo_programatico.yaml:29-111` deixam de existir, porque os aliases são globais e servem a todos os editais. O guardrail de `taxonomia.py` vale nos dois níveis: um nó com termo de ramo (militar, processual etc.) nunca recebe alias sem esse termo.

### Migração dos 1.869 temas, semi-automática

1. **Inventário.** Um CSV de `(fonte, materia, categoria, tema, assunto, n_questoes, 5 enunciados de exemplo)`. Começar por Português, Matemática, Raciocínio Lógico, Informática, Direito Administrativo e Direito Constitucional. Estimo pelos números do README que essas matérias concentram a maior parte do volume. Não conferi no banco.
2. **Esqueleto da árvore.** A união dos itens literais dos editais já cadastrados com os nós mais frequentes do PCI, revisada por uma pessoa. A BNCC serve de consulta para Português e Matemática. Meta: 15 a 30 conteúdos por matéria, não 158.
3. **Passada lexical.** Tirar acento e prefixos tipo `gramatica-`, `morfologia-` e `sintaxe-`, quebrar rótulos em "," e " e ", e agrupar com RapidFuzz. Só isso já deve juntar boa parte dos 8 nomes de concordância.
4. **Passada por embedding.** Cada alias vira um vetor do rótulo mais o centroide de até 20 enunciados dele. Cada nó vira o vetor do nome mais a descrição. Calcular o kNN e aplicar:
   - **Proposta automática:** similaridade ≥ 0,85 com margem ≥ 0,05 sobre o segundo nó, e sem violar o guardrail.
   - **Revisão por agente:** entre 0,70 e 0,85.
   - **Pessoa decide**, nó novo ou "sem correspondência": abaixo de 0,70.

   Os limiares são ponto de partida, para calibrar com uma amostra rotulada à mão.
5. **Revisão por agente com contrato.** Entrada e saída validadas por Pydantic: `{alias, no_slug|null, confianca, justificativa}`, com a mesma regra do `PROMPT_SISTEMA_JULGAMENTO` de `scripts/mapear_conteudo_edital.py:41-60` ("erra para excluir"). Dois agentes de modelos diferentes. Se concordam, vira "aceito-agente". Se discordam, vai para a fila humana.
6. **Revisão humana.** Por pull request no YAML, com um diff legível. Um alias aceito afeta todas as questões daquele rótulo de uma vez.
7. **Questões sem rótulo útil.** As 2.311 sem `conteudo_id`, as de categoria genérica e as em "Outros assuntos" são classificadas pelo enunciado (embedding mais agente). Grava-se `metodo` e `confianca` em `questao_taxo`, e só entra no simulado acima de um limiar.
8. **Desligar o legado.** O exportador passa a ler `questao_taxo` em vez do classificador por palavras (`exportar_questoes_edital.py:166-185`). `conteudo_mapper.py` e a criação automática de conteúdo em `db.py:242-248` são removidos. Conteúdo novo só nasce via YAML.

---

## D) Nível de confiança por questão

### Campos

Em `questoes`, ou numa tabela 1:1 `questao_procedencia`:

| Campo | Valores |
|---|---|
| `origem_tipo` | `prova_oficial_pdf`, `agregador_com_gabarito` (PCI), `agregador_sem_gabarito` (QC), `simulado_web`, `autoral_humano`, `modelo_ia` |
| `origem_url`, `arquivo_sha256`, `pagina`, `numero_na_prova`, `coletado_em`, `extrator` | Rastreio (ex.: `extrator = docling 2.x` ou `pdftotext`) |
| `gabarito_fonte` | `oficial_definitivo`, `oficial_preliminar`, `agregador`, `agente`, `humano`, `ausente` |
| `anulada`, `gabarito_alterado_pela_banca` | bool |
| `transcricao_status` | `integral`, `com_figura_recortada`, `figura_ausente`, `texto_base_ausente` |
| `nivel_confianca` | calculado: `A`, `B`, `C`, `D`, `X` |

Tabela `verificacao(questao_id, aspecto gabarito|transcricao|conteudo|atualidade, veredito confirma|contesta|incerto, gabarito_proposto, verificador, modelo, versao_tarefa, justificativa, criado_em)`. É aqui que entram os JSON de `provas_pdf/ibge_treino/auditoria/resultado/*.json`, em vez de `ajustes.json`.

### Regras

Uma função pura `calcular_nivel(procedencia, verificacoes) -> str`, testável e recalculada sempre que entra uma verificação:

| Nível | Regra |
|---|---|
| **X** (bloqueada) | Anulada, ou gabarito contestado por um gabarito oficial, ou `transcricao_status` com conteúdo faltando. Nunca sai em simulado. |
| **D** (contestada) | Pelo menos uma verificação contesta o gabarito e nenhuma fonte oficial confirma. Sai do padrão, aparece só com filtro explícito. |
| **A** (oficial) | `gabarito_fonte = oficial_definitivo`, conferido contra o PDF da banca (hash guardado), transcrição íntegra e nenhuma contestação aberta. |
| **B** (verificada) | Fonte não oficial, mas pelo menos 2 verificações independentes (modelos ou pessoas diferentes) confirmando, ou duas fontes distintas com o mesmo gabarito. Quando houver 3 ou mais veredictos, consolidar com Dawid-Skene (crowd-kit). |
| **C** (não verificada) | Padrão de agregador sem verificação. É o ponto de partida do PCI. |

- `modelo_ia` e `autoral_*` têm teto B e um selo separado de "questão modelo": nunca se apresentam como prova real.
- O backfill inicial aplica as auditorias já feitas: os 427 de Matemática e os 61 de Português viram D ou X **na questão**, não só no vínculo do edital.
- A primeira fila de auditoria deve ser Matemática do PCI, a taxa mais alta medida.

### No PDF e no simulado

- **Ao lado da origem de cada questão:** `[A] Cebraspe 2024, gabarito definitivo` ou `[C] PCI, gabarito não verificado`. Hoje esse texto vem de `origem()` em `exportar_questoes_edital.py:300-302`.
- **Na capa:** a distribuição, por exemplo "52 A, 30 B, 18 C".
- **Em apêndice opcional:** as contestadas, com a justificativa.
- **No filtro:** `--confianca-min` na CLI e um parâmetro equivalente na API.
  - O padrão inclui C e exclui D e X.
  - "Modo prova oficial" usa só A.
  - `por_edital.montar` passa a declarar a lacuna quando faltar questão no nível pedido, como já faz hoje com matéria (`simulados/por_edital.py:19,202`).

---

## E) Outras melhorias

- **Figuras.** Tabela `questao_asset(id, questao_id, tipo figura|tabela, arquivo, sha256, pagina, bbox, origem_url)`.
  - Docling localiza a figura, o pdfplumber recorta, e a tabela vai como HTML ou Markdown estruturado.
  - Imagens do PCI: baixar uma vez, guardar com hash e parar de baixar na hora de gerar o PDF (`gerar_simulado.py:127`).
  - O exportador por edital passa a desenhar a figura.
- **Configuração portátil.**
  - `pyproject.toml` com extras: `[pdf]`, `[ia]` (o anthropic vira opcional), `[docling]`.
  - `settings` lido de `.env` ou TOML, sem credencial padrão.
  - Um manifesto `provas/*.yaml` substitui `PROVAS`, com os casos de Cristalina viram dados do manifesto.
  - Fonte DejaVu empacotada, ou fallback.
  - `docker compose` com Postgres e pgvector, mais um banco de exemplo pequeno, sintético ou de questões oficiais de licença conferida.
  - Migrations separadas de `conectar()`, rodadas por comando próprio (`db.py:155-163`).
- **Distribuição só leitura.** Para quem não quer Postgres, publicar só os metadados e a taxonomia em Parquet ou SQLite. Os enunciados dependem da decisão jurídica da seção F.
- **Padrão de tarefa para agente.** `tarefas/<nome>/{TAREFA.md, entrada.schema.json, saida.schema.json, exemplos/}` para `transcrever_prova`, `auditar_gabarito`, `classificar_conteudo`, `revisar_alias` e `gerar_questao_modelo`.
  - Cada tarefa recebe um lote com IDs estáveis e devolve um JSONL.
  - `python -m tarefas validar arquivo.jsonl` valida antes de gravar no banco, e o resultado entra por pull request.
  - Registrar `modelo` e `versao_tarefa` em `verificacao`.
  - Um `AGENTS.md`, com `CLAUDE.md` e `GEMINI.md` apontando para ele, e skills no formato SKILL.md.
  - Opcional: um servidor MCP de consulta.
- **Quase-duplicatas.** Embedding mais MinHash do enunciado para ligar a mesma questão em PCI, QC e prova oficial. Isso dá confronto de gabarito de graça e ajuda a subir o nível de C para B.
- **Dívidas de camada, para quem for contribuir.**
  - `coletor_v2.py` grava no banco direto.
  - `consulplan/parser.py` faz `subprocess`.
  - `exportar_questoes_edital.py` tem 624 linhas misturando consulta, classificação e desenho de PDF.
  - CI no GitHub Actions com ruff e pytest num serviço Postgres. Hoje o CI depende do hook local.
- **`usada_em_simulado` é um inteiro global** (`db.py:61`). Num projeto multiusuário isso vira estado por usuário, e é ali que FSRS e TRI entram depois.
- **Estilos de banca como templates de dados** (Typst ou CSS) em vez de Python em `simulados/estilos/**`, para baixar a barreira de contribuição.

---

## F) O que não abrir no repositório público e cuidados legais


### Nunca versionar

- `perfil_chrome_scraper/` (sessão logada).
- `.env`, `banco_de_questoes.db` e dumps.
- `provas_pdf/`, `drive_ibge/`, `imagens_cache/`, `logs/`.
- Apostilas, por exemplo `apostila_conhecimentos_tecnicos.pdf` do IBGE e da Cesgranrio.
- PDFs gerados.
- Caminhos absolutos, inclusive os citados em docstrings (`scripts/importar_lote_cebraspe.py:6`).

### Não publicar como código

- **O coletor do QConcursos.** Ele usa login, conteúdo pago e navegador visível para passar pelo Cloudflare (`scraper_qc.py:21-23`, `salvar_html_exemplo.py`).
  - O subagente não conseguiu ler os termos: [Termos de Uso](https://www.qconcursos.com/termos-de-uso) e o [Termo de Adesão](https://www.qconcursos.com/checkout/termos-de-adesao) devolveram 403.
  - Um trecho de busca atribui ao Termo de Adesão a proibição de robôs e extração "em escala industrial". **Não conferido na fonte**, mas trate como proibição provável.
- **O coletor do PCI de forma ampla, ou qualquer forma de passar pelo CAPTCHA.** O `robots.txt` do PCI bloqueia `.pdf` e `.php` (lido pelo subagente). O PCI não tem página de termos, só política de privacidade, que não fala de scraping.

### Direitos autorais (leitura minha, não é parecer jurídico)

- **[Lei 9.610/98](https://www.planalto.gov.br/ccivil_03/leis/l9610.htm).** O art. 8º, IV exclui "atos oficiais" da proteção. Não está claro que prova de banca privada seja ato oficial, e eu não afirmo isso. O art. 7º, XIII protege base de dados pela seleção e organização: isso pesa contra copiar a organização do QC ou do PCI.
- **TJ-SP, Apelação 1112376-68.2021.8.26.0100 (2024).** Segundo a [notícia do ConJur](https://conjur.com.br/2024-abr-08/questoes-de-prova-nao-tem-protecao-de-direito-autoral-diz-tj-sp/), as questões não teriam originalidade protegida. É uma decisão estadual, por maioria, e só a notícia foi lida, não o acórdão.
- **O que continua protegido de qualquer jeito:** textos de apoio (crônicas e reportagens dentro da prova), imagens, comentários de professores e apostilas.
- **Recomendação:**
  - Publicar o **código** com licença permissiva (MIT ou Apache-2.0; o Apache-2.0 tem cláusula de patente).
  - Publicar a **taxonomia e os editais** como dados abertos (por exemplo CC-BY-4.0). Os editais são atos oficiais.
  - **Não publicar o acervo de questões.** Cada usuário coleta localmente das fontes oficiais, com a procedência gravada.
  - Se um dia publicar questões, só de provas oficiais e sem textos de apoio de terceiros, depois de consulta jurídica.

---

## G) Roteiro em fases

| Fase | O quê | Por quê primeiro |
|---|---|---|
| **0. Contenção** (1 a 2 dias) | Repositório novo só com `banco_questoes/`; histórico limpo; fixtures sintéticas; `.gitignore` completo; LICENSE; README dizendo que o acervo não é distribuído | Feita na criação do simulAI, em 01/12/2026 |
| **1. Contratos e portabilidade** (M) | Modelos Pydantic (`Questao`, `Procedencia`, `Verificacao`); `pyproject` com extras; settings sem caminho fixo; manifesto de provas no lugar de `PROVAS`; docker compose; migrations fora de `conectar()`; CI | Sem isso ninguém além do dono roda nada |
| **2. Procedência e confiança** (M) | Tabelas da seção D; backfill (PCI = C, oficial conferido = A); importar as auditorias existentes para `verificacao`; filtro `--confianca-min`; selo no PDF | Resolve o risco mais grave para quem estuda: gabarito errado em simulado |
| **3. Taxonomia canônica, Português e Matemática** (G) | YAML, aliases, pipeline lexical, embedding, agente e humano; `edital_item_no`; exportador lendo `questao_taxo` | Desbloqueia o "qualquer edital sem mapa manual" |
| **4. Tarefas para agente** (M) | `tarefas/` com esquemas e validador; AGENTS.md; skills | Permite que colaboradores com Claude Code, Gemini ou Codex contribuam com auditoria e classificação de forma verificável |
| **5. Figuras e tabelas** (M/G) | Docling e pdfplumber; `questao_asset`; PDF com imagem | Recupera questões hoje descartadas |
| **6. Coletores oficiais por banca** (M por banca) | FGV, IBFC, Avalia e Cesgranrio no padrão do coletor Cebraspe, com rate limit e `robots.txt` conferido | Fonte primária com nível A possível |
| **7. Estudo** (G) | Estado por usuário, FSRS, depois TRI com py-irt e catsim; questões modelo com selo próprio | Só faz sentido com dados confiáveis e usuários |

Para fechar os números deste relatório no banco, rode estas consultas: o total de `conteudo_id` por fonte, a distribuição de `conteudos` do PCI e a contagem de `imagens_urls` não vazias por fonte.
