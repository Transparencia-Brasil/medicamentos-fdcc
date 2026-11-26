#!/usr/bin/env bash
# Roda, em sequência, as tasks que levam das contratações do Compras.gov.br aos
# medicamentos comprados no DF, com os contratos. Para cada ano:
#
#   1. coleta-contratacoes: baixa as contratações do país;
#   2. mapeamento-ocds: separa o DF e os medicamentos, liga os contratos e grava
#      a tabela de itens e o pacote OCDS, só se a coleta do ano terminou com
#      código 0.
#
# Os contratos são baixados à parte, pela task coleta-contratos.
#
# Uso (de qualquer pasta, no Git Bash ou no WSL):
#   bash run-medicamentos-df.sh --anos 2025 2026
#
# Cada task grava seu próprio log em tasks/{task}/outputs/LOGS/. Este script
# termina com um resumo por ano e sai com o maior código entre os passos (0 tudo
# certo; 1 falha; 2 argumento inválido, ano não publicado ou entrada ausente).

set -euo pipefail

# Garante que o script rode a partir da raiz do repositório
cd "$(dirname "$0")" || { echo "Erro: não foi possível acessar a raiz do projeto." >&2; exit 1; }


# : ARGUMENTOS -----------------------------------------------------------------

ANOS=()
while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help)
      echo "Uso: bash run-medicamentos-df.sh [--anos ANO ...]"
      echo "Para cada ano (padrão: o atual), coleta as contratações e mapeia os medicamentos do DF para OCDS."
      exit 0
      ;;
    --anos)
      shift
      while [ $# -gt 0 ] && [[ "$1" != --* ]]; do
        ANOS+=("$1")
        shift
      done
      ;;
    *)
      echo "Erro: argumento não aceito: '$1'. Use --anos." >&2
      exit 2
      ;;
  esac
done

[ ${#ANOS[@]} -eq 0 ] && ANOS=("$(date +%Y)")
for ano in "${ANOS[@]}"; do
  if [[ ! "$ano" =~ ^[0-9]{4}$ ]]; then
    echo "Erro: ano inválido: '$ano'. Use quatro dígitos, como 2025." >&2
    exit 2
  fi
done
mapfile -t ANOS < <(printf '%s\n' "${ANOS[@]}" | sort -n -u)

# Python do mapeamento: o do .venv da raiz, se existir; senão, o do sistema. Cada
# candidato é executado antes de ser aceito, porque um python3 no PATH pode não
# funcionar (o atalho da Microsoft Store, um .venv quebrado ou, no WSL, um .exe
# sem interop).
PYTHON=""
for candidato in .venv/Scripts/python.exe .venv/bin/python python3 python; do
  if "$candidato" -c 'import sys; sys.exit(sys.version_info < (3, 10))' >/dev/null 2>&1; then
    PYTHON="$candidato"
    break
  fi
done
if [ -z "$PYTHON" ]; then
  echo "Erro: Python 3.10 ou superior não encontrado (nem no .venv da raiz, nem python3/python no PATH)." >&2
  exit 2
fi


# : PASSOS ---------------------------------------------------------------------

CODIGO_FINAL=0
atualiza_final() {
  if [ "$1" -gt "$CODIGO_FINAL" ]; then CODIGO_FINAL=$1; fi
}

# Roda um passo sem interromper este script quando ele falha; o código fica em CODIGO.
# Um código fora dos documentados (Ctrl-C, um Python que quebra) vira 1.
roda() {
  set +e
  "$@"
  CODIGO=$?
  set -e
  [ "$CODIGO" -le 2 ] || CODIGO=1
}

RESUMO=()
for ano in "${ANOS[@]}"; do
  echo ""
  echo "=== Ano $ano: coleta de contratações"
  roda bash tasks/coleta-contratacoes/src/run-coleta-contratacoes.sh --anos "$ano"
  CODIGO_COLETA=$CODIGO
  atualiza_final "$CODIGO_COLETA"

  # Sem uma coleta nova, o mapeamento leria uma coleta antiga sem avisar.
  if [ "$CODIGO_COLETA" -eq 0 ]; then
    echo ""
    echo "=== Ano $ano: mapeamento OCDS"
    roda "$PYTHON" tasks/mapeamento-ocds/src/mapeia_ocds.py --ano "$ano"
    CODIGO_MAPEAMENTO=$CODIGO
    atualiza_final "$CODIGO_MAPEAMENTO"
  else
    CODIGO_MAPEAMENTO="pulado"
  fi
  RESUMO+=("Ano $ano: coleta $CODIGO_COLETA, mapeamento $CODIGO_MAPEAMENTO")
done

echo ""
echo "=== Resumo"
printf '%s\n' "${RESUMO[@]}"
echo "Código de saída: $CODIGO_FINAL"
exit "$CODIGO_FINAL"
