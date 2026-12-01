---
name: auditar-questoes
description: Audita um lote de questões contra os conteúdos do edital e a fonte oficial (apostila ou lei) e devolve só as que têm problema: gabarito errado, fora da matéria ou do conteúdo, conteúdo errado, incompleta, outro idioma ou desatualizada. Use em questões de agregador ou de origem não verificada antes de entrarem em simulado.
---

# Auditar questões

## Objetivo

Achar, num lote, as questões que não podem entrar no simulado do jeito que estão. Questão de agregador entra como "não verificada" até passar por aqui.

Lição real: num agregador, a auditoria achou 427 de 2.412 gabaritos errados em Matemática. Uma amostra conferida à mão confirmou o agente em todas. Mesmo assim, a política é **excluir** a questão marcada e nunca trocar o gabarito por palpite.

## Entrada

Para cada questão do lote: `id`, `conteudo_atual`, `texto_base`, `enunciado`, `alternativas`, `gabarito`, `origem`.

Mais:

- os conteúdos do edital da matéria (texto literal, de `configuracoes_editais/*_conteudo_programatico.yaml`);
- a fonte oficial do conteúdo (apostila, lei, manual), na versão vigente.

## Como auditar cada questão

Faça nesta ordem e pare no primeiro problema que encontrar.

1. **Idioma.** O enunciado ou as alternativas estão em outro idioma que não o da prova (ex.: questão de inglês em Português)? `outro_idioma`.
2. **Completa?** Texto cortado, alternativa faltando ou vazia, enunciado que remete a figura, tabela ou texto que não veio? `incompleta`.
3. **Matéria.** O assunto pertence à matéria em que a questão está? Se não, `fora_da_materia`.
4. **Atualidade.** A questão é de edição antiga e contradiz a fonte atual? Exemplo: cargos e termos de censo antigo. `desatualizada`.
5. **Gabarito.** Resolva a questão você mesmo, passo a passo, **sem olhar o gabarito**, usando a fonte. Só depois compare. Se o resultado difere do gabarito, `gabarito_errado`.
6. **Conteúdo.** Compare com os itens do edital:
   - nenhum item do edital cobre o assunto: `fora_do_conteudo`;
   - existe um item que cobre, mas o `conteudo_atual` é outro: `conteudo_errado`, com o item exato em `conteudo_sugerido`.

Se a questão passou em tudo, **não entra na saída**.

## Regras

- **Marque `gabarito_errado` só com certeza.** Refaça a conta ou releia a fonte. Se restar dúvida, ou se mais de uma alternativa for defensável, não marque: deixe a questão de fora da saída.
- `gabarito_sugerido` é uma pista para o revisor. Não é correção, e ninguém troca o gabarito do banco por ele.
- `conteudo_sugerido` é o texto **exato** de um item do edital, ou `null`. Nunca parafraseie.
- Cada problema precisa de justificativa que o revisor consiga conferir: onde na fonte, ou qual conta.
- Questão com problema só pode ter um `problema`: o primeiro da ordem acima.

## Saída

Só JSON. Uma lista **apenas** das questões com problema (lista vazia se o lote estiver limpo). Cada item:

```json
{
  "id": 4821,
  "problema": "gabarito_errado",
  "conteudo_sugerido": null,
  "gabarito_sugerido": "C",
  "justificativa": "12 × 3 = 36 e 36 − 24 = 12, alternativa C; o gabarito diz B."
}
```

| Campo | Regra |
|---|---|
| `id` | o id recebido |
| `problema` | um de: `fora_da_materia`, `fora_do_conteudo`, `conteudo_errado`, `gabarito_errado`, `incompleta`, `outro_idioma`, `desatualizada` |
| `conteudo_sugerido` | item exato do edital (para `conteudo_errado`) ou `null` |
| `gabarito_sugerido` | letra A a E, só para `gabarito_errado` e só se tiver certeza; senão `null` |
| `justificativa` | até 25 palavras |

## Verificação (obrigatória)

Resultado de agente é hipótese até ser verificado.

1. Rode o validador:

   ```bash
   .venv/bin/python -m skills.validar auditoria auditoria.json
   ```

2. **Confira uma amostra** das questões marcadas (sugestão: 30, ou todas se forem menos) com revisor independente ou à mão, contra a fonte. Confira também uma amostra das **não** marcadas, para achar o que o agente deixou passar.
3. Se a amostra mostrar erro do agente, não aplique o lote: ajuste a instrução ou o lote e rode de novo.

## O que fazer com o resultado

- A questão marcada **sai do simulado** (exclusão). É a política do projeto.
- O gabarito do banco não é alterado por palpite do agente.
- `conteudo_sugerido` só reclassifica a questão depois de conferido.
