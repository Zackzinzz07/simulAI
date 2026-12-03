# simulAI

Um projeto aberto que ensina IA a montar material de estudo para concurso: questões, simulados e cadernos por conteúdo, no padrão da banca e no nível de dificuldade pedido.

A pessoa pede, por exemplo, "simulado do IBGE Recenseador, nível 3" ou "20 questões de Regência, nível 2, estilo Cesgranrio". O agente (Claude Code, Gemini CLI, Codex ou outro):

1. **Lê o edital** do concurso (`configuracoes_editais/`): matérias, conteúdos, quantidade de questões e padrão da banca.
2. **Usa questões reais** do acervo local da pessoa, se houver, já separadas por conteúdo e nível.
3. **Cria o que faltar com método** (`skills/gerar-questoes/`): questões reais como modelo, alternativas erradas que exploram confusões de verdade, nível pedido e trecho da fonte que prova o gabarito.
4. **Passa por um revisor independente**, que resolve sem ver o gabarito e reprova o que estiver ambíguo ou errado.
5. **Gera o PDF** no formato da banca, com o gabarito e a origem de cada questão.

O repositório guarda o conhecimento: método, editais, perfis de banca, taxonomia, código e verificações. **Ele não distribui questões.** Cada pessoa monta o próprio acervo na própria máquina, a partir de fontes abertas.

> Status: começo de vida. O código veio de um banco de questões pessoal usado na preparação para concursos (CBMDF e IBGE), e está sendo generalizado. Veja as limitações abaixo antes de usar.

## Resultado do primeiro teste

Rodada 1 do placar em 02/12/2026: concurso IBGE Recenseador (Cesgranrio), 3 capítulos da apostila, 45 questões por lado, avaliador cego automático de outra família (Claude Sonnet 5.5) com [placar/rubrica.md](placar/rubrica.md).

| Métrica | Gemini sem método | NotebookLM com a apostila | Gemini com o método | Provas oficiais |
|---|---|---|---|---|
| Questão aproveitável | 29% | 22% | 98% | 36% |
| Cobra o que não está na fonte | 53% | 29% | 0% | 47% |
| Certa é a mais longa | 31% | 56% | 2% | 20% |
| Nível obtido = nível pedido | 31% | 4% | 53% | n/a |

O método zera a invenção de conteúdo (0% cobrando o que não está na fonte) e ter só a apostila (NotebookLM) não basta. O ponto fraco ainda é acertar o nível pedido (53%). As provas oficiais tiveram aproveitável baixo porque 47% delas são de censos anteriores e cobram o que a apostila atual não traz.

Resultado preliminar: falta a revisão humana às cegas (20% de cada lado) e um segundo avaliador de outra família. Detalhes em [placar/execucoes/2026-12-02/resumo.md](placar/execucoes/2026-12-02/resumo.md).

## O que já funciona

Testado no material do IBGE Recenseador 2026:

- **Edital em YAML**, com matérias, pesos e conteúdo programático copiados do edital oficial (`configuracoes_editais/ibge*.yaml`).
- **Transcrição de provas oficiais em PDF por agente** (`skills/transcrever-prova/`), com conferência automática do gabarito contra a chave oficial. Em 17 cadernos, o gabarito bateu em todos.
- **Auditoria de questões por agente** (`skills/auditar-questoes/`): gabarito, conteúdo, questão incompleta ou desatualizada. Conferida por amostragem humana.
- **PDF por matéria e conteúdo**, e **simulados no quadro de questões do edital**, sem repetir questão entre simulados (`scripts/exportar_ibge_drive.py`).
- **Perfis de cobrança de 23 bancas** (`configuracoes_bancas/cobranca/`), medidos automaticamente a partir do acervo local (21 têm `aviso_amostra` por virem quase só de agregadores).
- **Estilo visual de caderno para 8 bancas** (`configuracoes_bancas/<banca>.yaml` e `simulados/estilos/`), layout universal para as demais e app web local (`web_api.py`, `web/`).
- **Placar comparativo** com rodada 1 executada ([placar/execucoes/2026-12-02/resumo.md](placar/execucoes/2026-12-02/resumo.md)).
- **CI no GitHub Actions** (`.github/workflows/testes.yml`) com Postgres 16, `ruff` nos arquivos alterados e `pytest`.

## Comece por aqui (sem banco de dados)

Para gerar questões usando suas próprias apostilas ou leis, não precisa instalar Postgres nem montar acervo. A pasta `provas_pdf/` está no `.gitignore`: coloque nela suas apostilas, provas e arquivos de saída; nada dali vai para o git.

### Com Claude Code, Gemini CLI ou Codex

Clone o repositório e abra o agente na pasta do projeto:

```bash
git clone https://github.com/Zackzinzz07/simulAI.git
```

Coloque a apostila em `provas_pdf/` e faça um pedido indicando o método (`skills/gerar-questoes/SKILL.md`), os critérios de nível (`docs/niveis.md`) e o arquivo da fonte:

```text
Siga skills/gerar-questoes/SKILL.md. Gere 10 questões de <item do edital>, banca FGV, nível 2, fonte provas_pdf/apostila.pdf. Salve em provas_pdf/questoes.json.
```

Sem fonte, o agente não gera. Depois, rode o validador de geração (usa só a biblioteca padrão do Python, sem instalar pacotes e sem Postgres):

```bash
python3 -m skills.validar geracao provas_pdf/questoes.json
```

Para revisar as questões geradas, use um modelo de outra família como revisor cego, sem mostrar o gabarito.

### Com NotebookLM

Dá para usar só a parte de instruções do método. Suba como fontes no caderno: sua apostila, `skills/gerar-questoes/SKILL.md`, `docs/niveis.md` e o perfil da banca (`configuracoes_bancas/cobranca/<banca>.yaml`; se o NotebookLM não aceitar o arquivo `.yaml`, cole o conteúdo como fonte de texto). Depois peça:

```text
Siga skills/gerar-questoes/SKILL.md e docs/niveis.md. Gere 10 questões de <item do edital>, banca FGV, nível 2, usando só a apostila como fonte.
```

No NotebookLM não rodam o validador nem o revisor cego automático. No placar, o NotebookLM só com a apostila teve 22% de questões aproveitáveis; o NotebookLM com o método ainda não foi medido.

### Só o PDF no estilo da banca

Para montar cadernos em PDF no formato visual da banca usando um banco local de questões, siga a seção abaixo (exige Postgres e acervo).

## Como rodar o acervo completo (Postgres)

Precisa de Python 3.12+ e PostgreSQL.

```bash
python -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
cp .env.example .env
```

Edite o `.env` com `DATABASE_URL` e `TEST_DATABASE_URL`. Crie os bancos no Postgres antes da primeira conexão (`banco_questoes` e `banco_questoes_test`, no padrão de `.env.example`); as tabelas são criadas automaticamente na primeira conexão.

Fluxo do exemplo do IBGE:

```bash
bash scripts/baixar_provas_ibge.sh
```

Depois de transcrever as provas com a skill `transcrever-prova` (JSONs em `provas_pdf/ibge_treino/extraido/`):

```bash
.venv/bin/python -m scripts.importar_vinculos_ibge
```

Para exportar a pasta de estudo e os simulados em PDF, salve também a apostila em `provas_pdf/ibge_treino/apostila_conhecimentos_tecnicos.pdf` (ela não é baixada por `scripts/baixar_provas_ibge.sh`) e garanta as fontes DejaVu em `/usr/share/fonts/truetype/dejavu/`:

```bash
.venv/bin/python -m scripts.exportar_ibge_drive --simulados 5
```

App web local (`http://localhost:8000`):

```bash
.venv/bin/python -m uvicorn web_api:app --reload
```

Testes (usam o banco de `TEST_DATABASE_URL`; comando do CI, pulando os casos listados na limitação 12):

```bash
.venv/bin/pytest --ignore=tests/test_ui_integration.py --deselect tests/test_db.py::test_migration_004_agrupa_variantes_de_materia_e_faz_backfill
```

## Estrutura

| Pasta | O que tem |
|---|---|
| `configuracoes_editais/` | Editais em YAML (matérias, pesos, conteúdo programático literal) |
| `configuracoes_bancas/`, `simulados/estilos/` | Perfil de cobrança medido (`cobranca/`), estilo visual do caderno e layout |
| `skills/` | Tarefas para agentes: instrução, formato de saída e verificação |
| `placar/` | O teste comparativo que decide se uma mudança na geração entra |
| `scrapers/` | Coletores (automação) e parsers (funções puras) por fonte |
| `scripts/` | Importação, auditoria e exportação de PDFs |
| `simulados/` | Montagem de simulado por edital e geração do PDF |
| `taxonomia.py`, `mapeamento_conteudos.yaml` | Tradução entre o nome no edital e o nome no banco |
| `db.py`, `migrations/` | Persistência (PostgreSQL) |
| `docs/` | Níveis de dificuldade, pesquisa inicial e decisões |

As regras de arquitetura (camadas, tamanho de arquivo, conexões) estão em [AGENTS.md](AGENTS.md). Agentes e pessoas seguem o mesmo arquivo.

## Limitações técnicas conhecidas

Cada item é um lugar onde dá para ajudar.

1. **Taxonomia fragmentada.** Cada fonte usa o próprio nome para o mesmo conteúdo. No acervo de teste há 1.869 temas diferentes, e "concordância" aparece com 8 nomes. Hoje cada edital precisa de um mapa manual de tema para conteúdo (`temas_pci` em `configuracoes_editais/ibge_recenseador_conteudo_programatico.yaml`).
2. **Sem nível de confiança por questão.** O banco não registra de onde veio o gabarito (oficial definitivo, preliminar, agregador, agente) nem quem o conferiu. A auditoria tira a questão do edital, mas ela continua no banco.
3. **Gabaritos errados em agregadores.** Na auditoria do material do IBGE, 427 de 2.412 questões de Matemática e 61 de 1.293 de Português vindas de um agregador tinham gabarito errado. Uma amostra foi conferida à mão, e o agente estava certo em todas. Tudo que vem de agregador deve entrar como "não verificado".
4. **Questões com figura, mapa ou tabela são descartadas.** A extração de PDF é só de texto.
5. **Configuração presa ao primeiro uso.** A lista de provas é fixa em `scripts/exportar_questoes_edital.py`, há casos especiais de concursos do autor, o Postgres é obrigatório, a criação de tabelas roda em `db.conectar()` e as migrações rodam na primeira conexão de cada processo.
6. **Nível de dificuldade difícil de acertar.** A ideia de usar um modelo pequeno respondendo "no chute" como medida de dificuldade **não funcionou**: ele acertou 5 de 5 questões oficiais, inclusive a mais difícil, em 3 rodadas. Provavelmente essas provas estão no treino dos modelos. O nível sai de critérios objetivos (`docs/niveis.md`) e, depois, do acerto de pessoas reais. No placar, o método acertou o nível pedido em 53% das questões.
7. **Placar preliminar.** A rodada 1 usou um único avaliador automático (Claude Sonnet 5.5), sem revisão humana às cegas (20% de cada lado) nem segundo avaliador de outra família. Só cobriu uma rodada, um concurso (IBGE Recenseador) e uma banca (Cesgranrio).
8. **Questão repetida entre fontes só é detectada se o texto for idêntico.**
9. **Poucos coletores de banca oficial.** O coletor de agregador (PCI, `scrapers/pci/`) é opcional e roda na máquina de quem quiser, com pausa entre páginas e sem furar CAPTCHA. Fontes que exigem login ficam de fora.
10. **Alguns módulos furam a divisão de camadas.** Exemplos: `scrapers/pci/coletor_v2.py` grava direto no banco, e `scrapers/consulplan/parser.py` chama programa externo.
11. **Testes de parser sem fixture.** As provas e páginas salvas que os testes de parser usavam são de terceiros e não vêm no repositório. Esses testes são pulados até existirem fixtures sintéticas (`tests/fixtures/LEIA-ME.md`).
12. **Testes que já falhavam na origem.** `tests/test_db.py::test_migration_004_agrupa_variantes_de_materia_e_faz_backfill` falha. Os testes de `tests/test_ui_integration.py` precisam do navegador do Playwright (`.venv/bin/playwright install chromium`) e do app web rodando. O resto da suíte passa: 503 testes passam e 36 são pulados em 02/12/2026.
13. **Lint herdado.** `ruff check .` acusa cerca de 160 problemas em arquivos antigos. O hook só formata o arquivo editado, então eles somem conforme o código é mexido. Arrumar em lote também é bem-vindo.
14. **Perfis de banca ainda parciais.** Os perfis de cobrança foram medidos sobre acervo de agregadores (21 de 23 trazem `aviso_amostra`: leia o aviso antes de confiar). O estilo visual próprio de PDF cobre só 8 bancas (AOCP, Cebraspe, Cesgranrio, Consulplan, FGV, IADES, IBADE, IBFC), e as medidas de layout vieram de poucos cadernos.

## Como contribuir

Cada pessoa melhora uma peça sem precisar entender o resto:

- quem fez o concurso X sobe o edital em YAML;
- quem conhece a banca Y melhora o perfil dela (formato, estilo de cobrança, quanto cai de cada conteúdo);
- quem manja de Português refina a taxonomia;
- quem programa cria um coletor de banca oficial;
- quem usa agentes melhora uma skill, sempre com o formato de saída e a verificação junto.

## O placar

Toda mudança no jeito de gerar questões roda o mesmo teste e só entra se o placar melhorar ([placar/README.md](placar/README.md)). A rodada 1 já rodou ([placar/execucoes/2026-12-02/resumo.md](placar/execucoes/2026-12-02/resumo.md)). São quatro lados:

- questões reais de provas oficiais;
- IA sem método;
- NotebookLM com a apostila;
- IA com o método do projeto.

O que se mede:

- gabarito certo, em correção às cegas por modelo de outra família;
- qualidade das alternativas erradas;
- nível pedido contra nível obtido;
- custo por questão aproveitável.

## Bibliotecas avaliadas

Licenças conferidas em 01/12/2026.

| Para quê | Usar | Licença |
|---|---|---|
| Contratos das tarefas de agente | Pydantic | MIT |
| Taxonomia e questão repetida | sentence-transformers + multilingual-e5-large, RapidFuzz | Apache-2.0, MIT, MIT |
| PDF com figura, tabela e duas colunas | Docling | MIT |
| Revisão espaçada (depois) | py-fsrs | MIT |
| Dificuldade por TRI (quando houver respostas de usuários) | py-irt | MIT |
| Evitar | pymupdf4llm (AGPL-3.0), MinerU (licença fora do padrão), marker (pesos com restrição comercial) | |

A pesquisa completa está em [docs/pesquisa-inicial.md](docs/pesquisa-inicial.md).

## O que este projeto não faz

- Não distribui questões, provas, apostilas nem textos de terceiros.
- Não fura CAPTCHA, login nem bloqueio anti-robô.
- Não apresenta questão gerada por IA como se fosse prova real: ela tem selo próprio.

## Licença

Código sob [MIT](LICENSE). Editais e taxonomia em YAML podem ser reutilizados livremente com citação do projeto.
