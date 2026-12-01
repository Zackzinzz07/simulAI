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

## O que já funciona

Testado no material do IBGE Recenseador 2026:

- **Edital em YAML**, com matérias, pesos e conteúdo programático copiados do edital oficial (`configuracoes_editais/ibge*.yaml`).
- **Transcrição de provas oficiais em PDF por agente** (`skills/transcrever-prova/`), com conferência automática do gabarito contra a chave oficial. Em 17 cadernos, o gabarito bateu em todos.
- **Auditoria de questões por agente** (`skills/auditar-questoes/`): gabarito, conteúdo, questão incompleta ou desatualizada. Conferida por amostragem humana.
- **PDF por matéria e conteúdo**, e **simulados no quadro de questões do edital**, sem repetir questão entre simulados (`scripts/exportar_ibge_drive.py`).
- **Estilos de PDF por banca** (`simulados/estilos/`) e app web local (`web_api.py`, `web/`).

## Como rodar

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

Edite o `.env` com o endereço do seu Postgres. As tabelas são criadas na primeira conexão.

Fluxo do exemplo do IBGE:

```bash
bash scripts/baixar_provas_ibge.sh
```

Depois de transcrever as provas com a skill `transcrever-prova` (JSONs em `provas_pdf/ibge_treino/extraido/`):

```bash
.venv/bin/python -m scripts.importar_vinculos_ibge
```

```bash
.venv/bin/python -m scripts.exportar_ibge_drive --simulados 5
```

Testes (usam o banco de `TEST_DATABASE_URL`):

```bash
.venv/bin/pytest
```

## Estrutura

| Pasta | O que tem |
|---|---|
| `configuracoes_editais/` | Editais em YAML (matérias, pesos, conteúdo programático literal) |
| `configuracoes_bancas/`, `simulados/estilos/` | Perfil e estilo visual de cada banca |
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
5. **Configuração presa ao primeiro uso.** A lista de provas é fixa em `scripts/exportar_questoes_edital.py`, há casos especiais de concursos do autor, o Postgres é obrigatório e as migrações rodam a cada conexão.
6. **Nível de dificuldade ainda não medido.** A ideia de usar um modelo pequeno respondendo "no chute" como medida de dificuldade **não funcionou**: ele acertou 5 de 5 questões oficiais, inclusive a mais difícil, em 3 rodadas. Provavelmente essas provas estão no treino dos modelos. O nível sai de critérios objetivos (`docs/niveis.md`) e, depois, do acerto de pessoas reais.
7. **Método de geração ainda não medido.** O placar (`placar/`) está desenhado, mas ainda não foi rodado.
8. **Questão repetida entre fontes só é detectada se o texto for idêntico.**
9. **Poucos coletores de banca oficial.** O coletor de agregador (PCI, `scrapers/pci/`) é opcional e roda na máquina de quem quiser, com pausa entre páginas e sem furar CAPTCHA. Fontes que exigem login ficam de fora.
10. **Alguns módulos furam a divisão de camadas.** Exemplos: `scrapers/pci/coletor_v2.py` grava direto no banco, e `scrapers/consulplan/parser.py` chama programa externo.
11. **Testes de parser sem fixture.** As provas e páginas salvas que os testes de parser usavam são de terceiros e não vêm no repositório. Esses testes são pulados até existirem fixtures sintéticas (`tests/fixtures/LEIA-ME.md`).
12. **Testes que já falhavam na origem.** `tests/test_db.py::test_migration_004_agrupa_variantes_de_materia_e_faz_backfill` falha. Os testes de `tests/test_ui_integration.py` precisam do navegador do Playwright (`.venv/bin/playwright install chromium`) e do app web rodando. O resto da suíte passa: 437 testes em 01/12/2026.
13. **Lint herdado.** `ruff check .` acusa cerca de 160 problemas em arquivos antigos. O hook só formata o arquivo editado, então eles somem conforme o código é mexido. Arrumar em lote também é bem-vindo.

## Como contribuir

Cada pessoa melhora uma peça sem precisar entender o resto:

- quem fez o concurso X sobe o edital em YAML;
- quem conhece a banca Y melhora o perfil dela (formato, estilo de cobrança, quanto cai de cada conteúdo);
- quem manja de Português refina a taxonomia;
- quem programa cria um coletor de banca oficial;
- quem usa agentes melhora uma skill, sempre com o formato de saída e a verificação junto.

## O placar

Toda mudança no jeito de gerar questões roda o mesmo teste e só entra se o placar melhorar ([placar/README.md](placar/README.md)). São três lados:

- questões reais de provas oficiais;
- IA sem método;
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
