#!/usr/bin/env bash
# Baixa as provas do IBGE que estão abertas no site das bancas (FGV e IBFC) e a
# apostila da Cesgranrio, com pausa aleatória entre arquivos para não martelar
# o servidor. Rodar de novo só baixa o que falta.
#
# A prova de Agente Censitário de Qualidade 2026 (Instituto Avalia) também fica de
# fora: o PDF tem link assinado que expira, gerado por um POST na página da banca.
#
# O PCI Concursos NÃO entra aqui: o link do PDF só aparece depois do CAPTCHA
# (Cloudflare Turnstile) da página. Pausa não resolve CAPTCHA; esses arquivos
# são baixados à mão, ver provas_pdf/ibge_treino/PCI_BAIXAR_NO_NAVEGADOR.md.
#
# Uso: bash scripts/baixar_provas_ibge.sh [pausa_min] [pausa_max]
set -euo pipefail

DESTINO="$(dirname "$0")/../provas_pdf/ibge_treino/originais"
PAUSA_MIN="${1:-5}"
PAUSA_MAX="${2:-15}"
mkdir -p "$DESTINO"

FGV=https://conhecimento.fgv.br/sites/default/files/concursos
IBFC_CAD=https://servidor-arquivos.ibfc.org.br/publicacao_listas/2606-site-cadernos/pdfs
IBFC_GAB=https://servidor-arquivos.ibfc.org.br/publicacao_listas/2606-site-gabaritos-definitivo-laspkamejas/pdfs

# nome_do_arquivo URL
ARQUIVOS=(
  "fgv2021_recenseador.pdf $FGV/recenseador_-_caderno_tipo_01_-_internet_0.pdf"
  "fgv2021_recenseador_gab.pdf $FGV/ibge2021_gabarito_definitivo_rec.pdf"
  "fgv2021_acm_acs.pdf $FGV/agente_censitario_-_caderno_tipo_01_-_internet_0.pdf"
  "fgv2021_acm_acs_gab.pdf $FGV/ibge2021_gabarito_definitivo_cen.pdf"
  "fgv2026_apm.pdf $FGV/agente-de-pesquisa-e-mapeamento-apm-tipo-1.pdf"
  "fgv2026_scq.pdf $FGV/supervisor-de-coleta-e-qualidade-scq-tipo-1.pdf"
  "fgv_apm_scq_gab.pdf $FGV/gabarito-definitivo-ibge-apm.pdf"
  "ibfc2026_aca.pdf $IBFC_CAD/caderno_01_A.pdf"
  "ibfc2026_aca_gab.pdf $IBFC_GAB/GABARITO_IBFC_01_A.pdf"
  "ibfc2026_aci.pdf $IBFC_CAD/caderno_02_A.pdf"
  "ibfc2026_aci_gab.pdf $IBFC_GAB/GABARITO_IBFC_02_A.pdf"
  "ibfc2026_aor.pdf $IBFC_CAD/caderno_03_A.pdf"
  "ibfc2026_aor_gab.pdf $IBFC_GAB/GABARITO_IBFC_03_A.pdf"
  "ibfc2026_acr.pdf $IBFC_CAD/caderno_04_A.pdf"
  "ibfc2026_acr_gab.pdf $IBFC_GAB/GABARITO_IBFC_04_A.pdf"
  "ibfc2026_acs.pdf $IBFC_CAD/caderno_05_A.pdf"
  "ibfc2026_acs_gab.pdf $IBFC_GAB/GABARITO_IBFC_05_A.pdf"
)

primeiro=1
for item in "${ARQUIVOS[@]}"; do
  nome="${item%% *}"
  url="${item#* }"
  alvo="$DESTINO/$nome"
  if [[ -s "$alvo" ]] && file -b "$alvo" | grep -q '^PDF'; then
    echo "já tem  $nome"
    continue
  fi
  if [[ $primeiro -eq 0 ]]; then
    pausa=$((PAUSA_MIN + RANDOM % (PAUSA_MAX - PAUSA_MIN + 1)))
    echo "pausa   ${pausa}s"
    sleep "$pausa"
  fi
  primeiro=0
  curl -sSL --retry 3 --retry-delay 10 -A "Mozilla/5.0" -o "$alvo.tmp" "$url"
  if file -b "$alvo.tmp" | grep -q '^PDF'; then
    mv "$alvo.tmp" "$alvo"
    echo "baixou  $nome"
  else
    rm -f "$alvo.tmp"
    echo "FALHOU  $nome (não veio PDF) $url" >&2
  fi
done
