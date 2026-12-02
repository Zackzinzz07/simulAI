# Perfis e estilos de banca

Este diretório guarda dois tipos de arquivo, com papéis separados.

## 1. Perfil de cobrança (`cobranca/<slug>.yaml`)

Mede como a banca escreve as questões, gerado por `scripts/medir_perfil_banca.py` a partir do acervo local.

**Regra de conteúdo:** guarda só números agregados (formato, número de alternativas, tamanho do enunciado, % de negativa, afirmativas I/II/III, caso prático, palavra de comando e as 3 primeiras palavras mais comuns), nunca texto de questão.

São 23 bancas: Access, AOCP, Avança SP, Cebraspe, Cesgranrio, Consulplan, FAURGS, FCC, FEPESE, FGV, FUMARC, Fundatec, Fundep, IADES, IBADE, IBFC, IDECAN, IDIB, Legalle, Objetiva, Quadrix, Selecon e Vunesp.

21 dos 23 arquivos trazem o campo `aviso_amostra`, porque a amostra veio quase toda de agregadores: leia o aviso antes de confiar nos números.

**Caso especial:** `configuracoes_bancas/cesgranrio.yaml` (fora de `cobranca/`) traz, além do estilo visual, um perfil de cobrança medido à mão em 270 questões oficiais do IBGE, é mais detalhado e serve de exemplo de perfil feito com cuidado.

Para medir uma banca nova (exige acervo no Postgres e pelo menos 200 questões da banca):

```bash
python -m scripts.medir_perfil_banca <slug>
```

## 2. Estilo visual do caderno (`<banca>.yaml`)

Define a aparência do PDF, em conjunto com `simulados/estilos/<banca>.py`.

São 8 bancas com estilo próprio: AOCP, Cebraspe, Cesgranrio, Consulplan, FGV, IADES, IBADE e IBFC. As outras saem no layout universal (`simulados/estilos/universal.py`), múltipla escolha ou Certo/Errado.

O bloco `estilo_visual.layout`, aplicado por `simulados/estilos/layout.py`, tem 5 campos fechados:

| Campo | Valores permitidos |
|---|---|
| `numeracao` | `QUESTAO_N` \| `Questao_N` \| `N.` \| `N)` \| `N` |
| `letras` | `(A)` \| `A)` \| `a)` \| `A` |
| `divisor_colunas` | `nenhum` \| `linha` \| `linha_dupla` |
| `cabecalho_linha` | `nenhuma` \| `simples` \| `dupla` |
| `rodape_pagina` | `direita` \| `centro` \| `centro_elipse` |
