#!/usr/bin/env bash
# Executa o coletor de atas de registro de preços (repositório coletor-arp) e
# salva os ZIPs de atas e de itens do ano em tasks/coleta-arp/outputs/{ano}/.
#
# Uso (de qualquer pasta, no Git Bash ou no WSL):
#   bash tasks/coleta-arp/src/run-coleta-arp.sh --ano 2025
#
# O caminho do coletor vem de COLETOR_ARP_DIR, no ambiente ou no .env da raiz
# (o ambiente tem precedência). A validação do ano fica no coletor.
#
# Códigos de saída: os do coletor (0 arquivos salvos; 1 falha no download; 2 ano
# inválido, não publicado ou destino já existente) e 2 quando o coletor não é
# encontrado ou um argumento não é aceito por este script.

set -euo pipefail


# : SET DIR --------------------------------------------------------------------

# Garante que o script rode a partir da raiz do repositório
cd "$(dirname "$0")/../../.." || { echo "Erro: não foi possível acessar a raiz do projeto." >&2; exit 1; }
RAIZ="$(pwd)"
TASK_DIR="tasks/coleta-arp"


# : COLETOR --------------------------------------------------------------------

# Lê só a linha COLETOR_ARP_DIR do .env, sem carregar o arquivo inteiro.
if [ -z "${COLETOR_ARP_DIR:-}" ] && [ -f .env ]; then
  COLETOR_ARP_DIR="$(grep -E '^[[:space:]]*COLETOR_ARP_DIR=' .env | tail -n 1 | cut -d= -f2- | tr -d '\r' || true)"
  COLETOR_ARP_DIR="${COLETOR_ARP_DIR%\"}"
  COLETOR_ARP_DIR="${COLETOR_ARP_DIR#\"}"
fi

if [ -z "${COLETOR_ARP_DIR:-}" ]; then
  echo "Erro: defina COLETOR_ARP_DIR no .env ou no ambiente (ex.: ../coletor-arp)." >&2
  exit 2
fi

# Caminho relativo é resolvido a partir da raiz deste repositório
case "$COLETOR_ARP_DIR" in
  /*|[A-Za-z]:*) ;;
  *) COLETOR_ARP_DIR="$RAIZ/$COLETOR_ARP_DIR" ;;
esac

WRAPPER="$COLETOR_ARP_DIR/src/coletores/run-coleta-arp.sh"
if [ ! -f "$WRAPPER" ]; then
  echo "Erro: coletor não encontrado em '$WRAPPER'. Confira COLETOR_ARP_DIR." >&2
  exit 2
fi


# : ARGUMENTOS -----------------------------------------------------------------

# Só --ano é aceito: a task sempre baixa os dois arquivos do ano, e a pasta de
# destino é definida por ela, por isso --arquivo e --pasta-saida não são.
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
DESTINO="${TASK_DIR}/outputs/${ANO}"
LOG_DIR="${TASK_DIR}/outputs/LOGS"
LOG_FILE="${LOG_DIR}/run-coleta-arp-${ANO}-${AGORA}.log"
mkdir -p "$LOG_DIR"

COMMIT="$(git -C "$COLETOR_ARP_DIR" rev-parse --short HEAD 2>/dev/null || echo "desconhecido")"
# autocrlf=true evita falso positivo no WSL, cujo git compara os arquivos CRLF
# do checkout do Windows com o LF do repositório.
if [ -n "$(git -c core.autocrlf=true -C "$COLETOR_ARP_DIR" status --porcelain 2>/dev/null || true)" ]; then
  COMMIT="$COMMIT (git status indica alterações locais)"
fi

{
  echo "INÍCIO: $(date +"%d-%b-%Y %H:%M:%S")"
  echo "Coletor: $COLETOR_ARP_DIR"
  echo "Commit do coletor: $COMMIT"
  echo "Ano: $ANO"
  echo "Pasta de destino: $DESTINO"
  echo "Log: $LOG_FILE"
  echo ""
} | tee "$LOG_FILE"


# : RODAR COLETOR --------------------------------------------------------------

set +e
bash "$WRAPPER" --ano "$ANO" --pasta-saida "$DESTINO" 2>&1 | tee -a "$LOG_FILE"
CODIGO=${PIPESTATUS[0]}
set -e

{
  echo ""
  echo "FIM: $(date +"%d-%b-%Y %H:%M:%S") (código de saída $CODIGO)"
} | tee -a "$LOG_FILE"

exit "$CODIGO"
