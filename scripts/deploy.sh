#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$PROJECT_ROOT/.env"
STACK_FILE="$PROJECT_ROOT/docker-stack.yml"
STACK_NAME="${STACK_NAME:-scsi}"

usage() {
  cat <<'EOF'
Uso: ./scripts/deploy.sh [--check | --skip-build]

  --check       Valida .env, Swarm, Docker Secrets, redes e stack sem alterar serviços.
  --skip-build  Atualiza o código e a stack sem construir/publicar imagens.
  -h, --help    Mostra esta ajuda.
EOF
}

fail() {
  printf 'Erro: %s\n' "$1" >&2
  exit 1
}

mode=deploy
case "${1:-}" in
  "")
    ;;
  --check)
    mode=check
    ;;
  --skip-build)
    mode=skip-build
    ;;
  -h|--help)
    usage
    exit 0
    ;;
  *)
    usage >&2
    fail "opção desconhecida."
    ;;
esac
if (( $# > 1 )); then
  usage >&2
  fail "use apenas uma opção."
fi

cd "$PROJECT_ROOT"

validate_env_file() {
  [[ -f "$ENV_FILE" && ! -L "$ENV_FILE" ]] \
    || fail "o .env de produção está ausente ou não é um arquivo regular."

  local permissions
  permissions="$(stat -c '%a' -- "$ENV_FILE")" \
    || fail "não foi possível verificar as permissões do .env."
  if (( (8#$permissions & 077) != 0 )); then
    fail "o .env deve ser legível somente pelo proprietário (chmod 600)."
  fi

  local line key value
  local -A values=()
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line%$'\r'}"
    [[ "$line" =~ ^[[:space:]]*$ || "$line" =~ ^[[:space:]]*# ]] && continue
    [[ "$line" == *=* ]] || fail "o .env contém uma linha sem o formato KEY=VALUE."

    key="${line%%=*}"
    value="${line#*=}"
    [[ "$key" =~ ^[A-Z][A-Z0-9_]*$ ]] \
      || fail "o .env contém uma chave inválida."
    case "$key" in
      DEBUG|ALLOWED_HOSTS|CSRF_TRUSTED_ORIGINS|\
      POSTGRES_HOST|POSTGRES_PORT|POSTGRES_DB|POSTGRES_USER|\
      RABBITMQ_HOST|RABBITMQ_PORT|RABBITMQ_USER|RABBITMQ_VHOST|\
      CELERY_RESULT_BACKEND|CACHE_URL|\
      EMAIL_BACKEND|EMAIL_HOST|EMAIL_PORT|EMAIL_HOST_USER|EMAIL_USE_TLS|DEFAULT_FROM_EMAIL|\
      OPENCODE_GO_BASE_URL|AI_MODEL_NAME|LETSENCRYPT_EMAIL)
        ;;
      *)
        fail "o .env contém uma chave não permitida; use apenas variáveis não sensíveis."
        ;;
    esac
    [[ ! -v "values[$key]" ]] || fail "o .env contém uma chave duplicada."
    values["$key"]="$value"
  done < "$ENV_FILE"

  [[ "${values[DEBUG]:-}" == False ]] \
    || fail "DEBUG deve ser exatamente False no .env de produção."

  local allowed_host host has_localhost=false has_loopback=false
  local has_domain=false has_subdomains=false
  local -a allowed_hosts=()
  IFS=, read -r -a allowed_hosts <<< "${values[ALLOWED_HOSTS]:-}"
  for allowed_host in "${allowed_hosts[@]}"; do
    host="${allowed_host//[[:space:]]/}"
    [[ "$host" != "*" ]] || fail "ALLOWED_HOSTS não pode conter wildcard."
    case "$host" in
      localhost) has_localhost=true ;;
      127.0.0.1) has_loopback=true ;;
      portalcorretor.trade) has_domain=true ;;
      .portalcorretor.trade) has_subdomains=true ;;
    esac
  done
  [[ "$has_localhost" == true && "$has_loopback" == true \
    && "$has_domain" == true && "$has_subdomains" == true ]] \
    || fail "ALLOWED_HOSTS deve conter o domínio de produção, subdomínios, localhost e 127.0.0.1."

  local origin has_https_domain=false has_https_subdomains=false
  local -a trusted_origins=()
  IFS=, read -r -a trusted_origins <<< "${values[CSRF_TRUSTED_ORIGINS]:-}"
  for origin in "${trusted_origins[@]}"; do
    [[ "$origin" == https://* ]] \
      || fail "CSRF_TRUSTED_ORIGINS deve conter somente origens HTTPS."
    case "$origin" in
      https://portalcorretor.trade) has_https_domain=true ;;
      https://*.portalcorretor.trade) has_https_subdomains=true ;;
    esac
  done
  [[ "$has_https_domain" == true && "$has_https_subdomains" == true ]] \
    || fail "CSRF_TRUSTED_ORIGINS deve conter o domínio HTTPS e seu wildcard."

  [[ "${values[POSTGRES_HOST]:-}" == db \
    && "${values[POSTGRES_PORT]:-}" == 5432 \
    && "${values[POSTGRES_DB]:-}" == scsi \
    && "${values[POSTGRES_USER]:-}" == scsi ]] \
    || fail "a configuração PostgreSQL deve corresponder ao serviço db do stack."
  [[ "${values[RABBITMQ_HOST]:-}" == rabbitmq \
    && "${values[RABBITMQ_PORT]:-}" == 5672 \
    && "${values[RABBITMQ_USER]:-}" == scsi \
    && "${values[RABBITMQ_VHOST]:-}" == scsi ]] \
    || fail "a configuração RabbitMQ deve corresponder ao serviço e vhost do stack."
  [[ "${values[CACHE_URL]:-}" == redis://redis:6379/1 \
    && "${values[CELERY_RESULT_BACKEND]:-}" == redis://redis:6379/0 ]] \
    || fail "os backends Redis devem corresponder aos serviços e bancos do stack."

  [[ -n "${values[EMAIL_HOST]:-}" \
    && -n "${values[EMAIL_HOST_USER]:-}" \
    && -n "${values[DEFAULT_FROM_EMAIL]:-}" \
    && "${values[EMAIL_USE_TLS]:-}" == True \
    && -n "${values[LETSENCRYPT_EMAIL]:-}" ]] \
    || fail "preencha SMTP/TLS e o email do Let's Encrypt no .env de produção."
  [[ -z "${values[EMAIL_BACKEND]:-}" \
    || "${values[EMAIL_BACKEND]}" == django.core.mail.backends.smtp.EmailBackend ]] \
    || fail "EMAIL_BACKEND deve usar SMTP em produção."

  export LETSENCRYPT_EMAIL="${values[LETSENCRYPT_EMAIL]}"
}

validate_swarm_prerequisites() {
  command -v docker >/dev/null 2>&1 || fail "Docker CLI não está disponível."

  local docker_info swarm_state
  docker_info="$(docker info 2>/dev/null)" \
    || fail "não foi possível consultar o estado do Docker Swarm."
  swarm_state="$(awk -F': ' \
    '$1 ~ /^[[:space:]]*Swarm$/ {print $2; exit}' <<< "$docker_info")"
  [[ "$swarm_state" == active ]] || fail "Docker Swarm não está ativo."

  local secret
  local -a required_secrets=(
    CLOUDFLARE_DNS_API_TOKEN_v2
    scsi_postgres_password
    scsi_rabbitmq_password
    scsi_secret_key
    scsi_email_host_password
    scsi_opencode_go_api_key
  )
  for secret in "${required_secrets[@]}"; do
    docker secret inspect "$secret" >/dev/null 2>&1 \
      || fail "Docker Secret obrigatório ausente: $secret."
  done

  local network metadata driver scope internal
  local -a required_networks=(traefik_public scsi_v1_egress)
  for network in "${required_networks[@]}"; do
    metadata="$(docker network inspect \
      --format '{{.Driver}} {{.Scope}} {{.Internal}}' "$network" 2>/dev/null)" \
      || fail "rede Docker externa ausente: $network."
    read -r driver scope internal <<< "$metadata"
    [[ "$driver" == overlay && "$scope" == swarm && "$internal" == false ]] \
      || fail "a rede $network deve ser overlay externa e não isolada."
  done
}

validate_stack_file() {
  [[ -f "$STACK_FILE" ]] || fail "docker-stack.yml não foi encontrado."
  docker stack config --compose-file "$STACK_FILE" >/dev/null \
    || fail "docker-stack.yml não passou na validação do Docker."
}

validate_env_file
validate_swarm_prerequisites
validate_stack_file

if [[ "$mode" == check ]]; then
  printf 'Validação concluída: .env, Swarm, Docker Secrets, redes e stack estão prontos.\n'
  exit 0
fi

branch="$(git branch --show-current)"
[[ "$branch" == main ]] || fail "o deploy deve partir da branch main."
if [[ -n "$(git status --porcelain)" ]]; then
  fail "há alterações locais; faça commit ou remova arquivos não rastreados antes do deploy."
fi

git pull --ff-only origin main

# Revalida o arquivo depois da atualização para não implantar uma stack recém-alterada sem verificá-la.
validate_env_file
validate_swarm_prerequisites
validate_stack_file

if [[ "$mode" != skip-build ]]; then
  commit_tag="$(git rev-parse --short=12 HEAD)"
  app_image=ghcr.io/enzoa7/scsi
  rabbitmq_image=ghcr.io/enzoa7/scsi-rabbitmq

  docker build --pull \
    --tag "$app_image:latest" \
    --tag "$app_image:$commit_tag" \
    --file Dockerfile \
    .
  docker build --pull \
    --tag "$rabbitmq_image:latest" \
    --tag "$rabbitmq_image:$commit_tag" \
    --file docker/rabbitmq/Dockerfile \
    .

  docker push "$app_image:latest"
  docker push "$app_image:$commit_tag"
  docker push "$rabbitmq_image:latest"
  docker push "$rabbitmq_image:$commit_tag"
fi

docker stack deploy \
  --detach=false \
  --compose-file "$STACK_FILE" \
  --with-registry-auth \
  "$STACK_NAME"

for service in app celery_worker celery_beat; do
  docker service update --force --detach=false "${STACK_NAME}_${service}"
done

printf 'Deploy do stack %s concluído.\n' "$STACK_NAME"
