#!/usr/bin/env bash
# Executa o coletor de empenhos do Portal da Transparência do DF (repositório
# coletor-empenhos) e salva o Despesa_{ano}.zip em tasks/coleta-empenhos/outputs/.
#
# Uso (de qualquer pasta, no Git Bash ou no WSL):
#   bash tasks/coleta-empenhos/src/run-coleta-empenhos.sh --ano 2025
#
# O caminho do coletor vem de COLETOR_EMPENHOS_DIR, no ambiente ou no .env da
# raiz (o ambiente tem precedência). A validação do ano fica no coletor.
#
# Códigos de saída: os do coletor (0 arquivo salvo; 1 falha no download; 2 ano
# inválido, não publicado ou destino já existente) e 2 quando o coletor não é
# encontrado ou um argumento não é aceito por este script.

set -euo pipefail


# : SET DIR --------------------------------------------------------------------

# Garante que o script rode a partir da raiz do repositório
cd "$(dirname "$0")/../../.." || { echo "Erro: não foi possível acessar a raiz do projeto." >&2; exit 1; }
RAIZ="$(pwd)"
TASK_DIR="tasks/coleta-empenhos"


# : COLETOR --------------------------------------------------------------------

# Lê só a linha COLETOR_EMPENHOS_DIR do .env, sem carregar o arquivo inteiro.
if [ -z "${COLETOR_EMPENHOS_DIR:-}" ] && [ -f .env ]; then
  COLETOR_EMPENHOS_DIR="$(grep -E '^[[:space:]]*COLETOR_EMPENHOS_DIR=' .env | tail -n 1 | cut -d= -f2- | tr -d '\r' || true)"
  COLETOR_EMPENHOS_DIR="${COLETOR_EMPENHOS_DIR%\"}"
  COLETOR_EMPENHOS_DIR="${COLETOR_EMPENHOS_DIR#\"}"
fi

if [ -z "${COLETOR_EMPENHOS_DIR:-}" ]; then
  echo "Erro: defina COLETOR_EMPENHOS_DIR no .env ou no ambiente (ex.: ../coletor-empenhos)." >&2
  exit 2
fi

# Caminho relativo é resolvido a partir da raiz deste repositório
case "$COLETOR_EMPENHOS_DIR" in
  /*|[A-Za-z]:*) ;;
  *) COLETOR_EMPENHOS_DIR="$RAIZ/$COLETOR_EMPENHOS_DIR" ;;
esac

WRAPPER="$COLETOR_EMPENHOS_DIR/src/coletores/run-coleta-empenhos.sh"
if [ ! -f "$WRAPPER" ]; then
  echo "Erro: coletor não encontrado em '$WRAPPER'. Confira COLETOR_EMPENHOS_DIR." >&2
  exit 2
fi


# : ARGUMENTOS -----------------------------------------------------------------

# Só --ano é aceito. O destino é definido por esta task, por isso --saida não é.
ANO=""
while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help) exec bash "$WRAPPER" --help ;;
    --ano) ANO="${2:-}"; shift 2 || shift ;;
    --ano=*) ANO="${1#*=}"; shift ;;
    *)
      echo "Erro: argumento não aceito: '$1'. Use --ano." >&2
      exit 2
      ;;
  esac
done


# : SAÍDA E LOG ----------------------------------------------------------------

AGORA="$(date +%Y%m%d_%H%M%S)"
# Caminho relativo à raiz: funciona também com o Python do Windows chamado pelo WSL.
DESTINO="${TASK_DIR}/outputs/${ANO}/${AGORA}_despesa_${ANO}.zip"
LOG_DIR="${TASK_DIR}/outputs/LOGS"
LOG_FILE="${LOG_DIR}/run-coleta-empenhos-${ANO}-${AGORA}.log"
mkdir -p "$LOG_DIR"

COMMIT="$(git -C "$COLETOR_EMPENHOS_DIR" rev-parse --short HEAD 2>/dev/null || echo "desconhecido")"
# autocrlf=true evita falso positivo no WSL, cujo git compara os arquivos CRLF
# do checkout do Windows com o LF do repositório.
if [ -n "$(git -c core.autocrlf=true -C "$COLETOR_EMPENHOS_DIR" status --porcelain 2>/dev/null || true)" ]; then
  COMMIT="$COMMIT (git status indica alterações locais)"
fi

{
  echo "INÍCIO: $(date +"%d-%b-%Y %H:%M:%S")"
  echo "Coletor: $COLETOR_EMPENHOS_DIR"
  echo "Commit do coletor: $COMMIT"
  echo "Ano: $ANO"
  echo "Destino: $DESTINO"
  echo "Log: $LOG_FILE"
  echo ""
} | tee "$LOG_FILE"


# : RODAR COLETOR --------------------------------------------------------------

set +e
bash "$WRAPPER" --ano "$ANO" --saida "$DESTINO" 2>&1 | tee -a "$LOG_FILE"
CODIGO=${PIPESTATUS[0]}
set -e

{
  echo ""
  echo "FIM: $(date +"%d-%b-%Y %H:%M:%S") (código de saída $CODIGO)"
} | tee -a "$LOG_FILE"

exit "$CODIGO"
