# Como contribuir com o simulAI

Pessoas e agentes seguem as mesmas diretrizes, concentradas em [AGENTS.md](AGENTS.md). Este guia resume o essencial para preparar o ambiente, rodar testes e lint como o CI e propor mudanças.

## Regras do projeto

Resumo da seção 0 de [AGENTS.md](AGENTS.md) (leia o arquivo completo antes de alterar código):

- **Sem distribuição de questões:** o repositório guarda método, editais, perfis de banca, taxonomia e código. Provas, questões, apostilas e textos de terceiros ficam apenas na máquina local (`provas_pdf/` está no `.gitignore`, banco local fora do git).
- **Sem furar bloqueios:** coletores leem apenas fontes abertas, com pausa entre requisições; fontes que exigem login ficam de fora e não se fura CAPTCHA nem bloqueio anti-robô.
- **Procedência obrigatória:** toda questão registra de onde veio, quem afirmou o gabarito e quem conferiu. Questão de agregador entra como "não verificada"; questão gerada por IA tem selo próprio e nunca se apresenta como prova real.
- **Verificação e placar:** resultado de agente é hipótese até ser verificado por script ou revisor independente. Mudança no jeito de gerar questões só entra se melhorar no placar ([placar/README.md](placar/README.md)).
- **Arquitetura, conexões, código e editais:** limites de linhas por arquivo, separação de camadas, ciclo de vida de conexões, tipagem estrita e regras de editais (`configuracoes_editais/*.yaml`) estão em [AGENTS.md](AGENTS.md) (seções 1 a 4).

## Preparar o ambiente

Para o acervo completo e os testes, você precisa de **Python 3.12+** e **PostgreSQL** (o CI usa Python 3.12 e Postgres 16). Para usar só a geração de questões (`skills/gerar-questoes/SKILL.md`) e o validador (`python3 -m skills.validar geracao provas_pdf/questoes.json`), não é preciso instalar pacotes nem Postgres.

Ambiente completo:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
```

Edite `.env` configurando `DATABASE_URL` e `TEST_DATABASE_URL` (usado pelo `pytest`). As tabelas são criadas na primeira conexão. O `requirements.txt` já inclui `pytest` e `ruff`.

Para rodar também `tests/test_ui_integration.py`, instale o navegador do Playwright (`.venv/bin/playwright install chromium`) e mantenha o app web rodando.

## Rodar testes e lint como o CI

O workflow [.github/workflows/testes.yml](.github/workflows/testes.yml) roda em `pull_request` e em `push` para `main`, com Postgres 16, `DATABASE_URL`, `TEST_DATABASE_URL` e `COLETA_DISPONIVEL="0"`.

### Lint e formatação (`ruff`)

O [ruff.toml](ruff.toml) define `line-length = 100` e as regras `E` (estilo), `F` (bugs óbvios) e `I` (ordenação de imports). Como arquivos antigos ainda têm cerca de 160 avisos herdados, o CI verifica apenas os `.py` alterados (`git diff --name-only --diff-filter=ACMR`):

```bash
.venv/bin/ruff check <arquivos_alterados.py>
.venv/bin/ruff format --check <arquivos_alterados.py>
```

### Suíte de testes (`pytest`)

Com `COLETA_DISPONIVEL=0` (como no CI), rode:

```bash
COLETA_DISPONIVEL=0 .venv/bin/pytest -q \
  --ignore=tests/test_ui_integration.py \
  --deselect tests/test_db.py::test_migration_004_agrupa_variantes_de_materia_e_faz_backfill
```

`tests/test_ui_integration.py` é ignorado no CI por exigir navegador e app web rodando; `test_migration_004_agrupa_variantes_de_materia_e_faz_backfill` já falhava na origem; testes de parser que dependem de provas e páginas de terceiros são pulados até existirem fixtures sintéticas (`tests/fixtures/LEIA-ME.md`).

## Como propor mudança

Dá para melhorar uma peça isolada sem precisar dominar o restante (veja também as limitações conhecidas em [README.md](README.md)):

- **Editais** em `configuracoes_editais/`: sempre do edital oficial publicado, com `fonte_edital` e `# CONFERIR` quando o peso individual não vem explícito (ver [AGENTS.md](AGENTS.md), seção 4).
- **Perfis e estilos de banca** em `configuracoes_bancas/` e `simulados/estilos/`.
- **Taxonomia** em `taxonomia.py` e `mapeamento_conteudos.yaml`.
- **Coletores de banca oficial** em `scrapers/`, seguindo a divisão de camadas de [AGENTS.md](AGENTS.md).
- **Skills de agente** em `skills/`, sempre com formato de saída e verificação.
- **Lint herdado e limitações técnicas** listadas em [README.md](README.md).

Antes de abrir o *pull request*:

1. Verifique conformidade com [AGENTS.md](AGENTS.md) (limites de arquivo, camadas, conexões e tipagem).
2. Confirme que nada de `provas_pdf/` nem material de terceiros entrou nas alterações.
3. Rode `ruff check`, `ruff format --check` nos `.py` alterados e `pytest` como o CI.
4. Se mudar a geração de questões, rode o comparativo em [placar/README.md](placar/README.md).
5. O código usa licença MIT ([LICENSE](LICENSE)) e editais/taxonomia em YAML podem ser reutilizados livremente com citação do projeto; ao propor novas bibliotecas, confira as avaliadas e evitadas em [README.md](README.md).
