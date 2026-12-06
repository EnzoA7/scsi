#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
TEMP_ROOT="$(mktemp -d)"
trap 'rm -rf -- "$TEMP_ROOT"' EXIT

mkdir -p "$TEMP_ROOT/project/scripts" "$TEMP_ROOT/bin"
cp "$PROJECT_ROOT/scripts/deploy.sh" "$TEMP_ROOT/project/scripts/deploy.sh"
touch "$TEMP_ROOT/project/docker-stack.yml"
chmod +x "$TEMP_ROOT/project/scripts/deploy.sh"

cat > "$TEMP_ROOT/project/.env" <<'EOF'
DEBUG=False
ALLOWED_HOSTS=portalcorretor.trade,.portalcorretor.trade,localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=https://portalcorretor.trade,https://*.portalcorretor.trade
POSTGRES_HOST=db
POSTGRES_PORT=5432
POSTGRES_DB=scsi
POSTGRES_USER=scsi
RABBITMQ_HOST=rabbitmq
RABBITMQ_PORT=5672
RABBITMQ_USER=scsi
RABBITMQ_VHOST=scsi
CELERY_RESULT_BACKEND=redis://redis:6379/0
CACHE_URL=redis://redis:6379/1
EMAIL_HOST=smtp.example.test
EMAIL_PORT=587
EMAIL_HOST_USER=deploy@example.test
EMAIL_USE_TLS=True
DEFAULT_FROM_EMAIL=deploy@example.test
OPENCODE_GO_BASE_URL=https://opencode.ai/inference/openai/v1
AI_MODEL_NAME=MiMo-V2.6-Flash
LETSENCRYPT_EMAIL=deploy@example.test
EOF
chmod 600 "$TEMP_ROOT/project/.env"

cat > "$TEMP_ROOT/bin/docker" <<'EOF'
#!/usr/bin/env bash
set -Eeuo pipefail

case "$1" in
  info)
    printf 'active\n'
    ;;
  secret)
    [[ "$2" != CLOUDFLARE_DNS_API_TOKEN ]] || exit 98
    exit 0
    ;;
  network)
    printf 'overlay swarm false\n'
    ;;
  stack)
    exit 0
    ;;
  *)
    printf 'Comando Docker inesperado no teste.\n' >&2
    exit 97
    ;;
esac
EOF
chmod +x "$TEMP_ROOT/bin/docker"

if ! output="$(PATH="$TEMP_ROOT/bin:$PATH" "$TEMP_ROOT/project/scripts/deploy.sh" --check 2>&1)"; then
  printf '%s\n' "$output" >&2
  exit 1
fi
[[ "$output" == *"Validação concluída"* ]]

cat > "$TEMP_ROOT/project/.env" <<'EOF'
DEBUG=True
ALLOWED_HOSTS=portalcorretor.trade,.portalcorretor.trade,localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=https://portalcorretor.trade,https://*.portalcorretor.trade
EOF
chmod 600 "$TEMP_ROOT/project/.env"
if output="$(PATH="$TEMP_ROOT/bin:$PATH" "$TEMP_ROOT/project/scripts/deploy.sh" --check 2>&1)"; then
  printf 'A validação deveria rejeitar DEBUG=True.\n' >&2
  exit 1
fi
[[ "$output" == *"DEBUG deve ser exatamente False"* ]]

cat > "$TEMP_ROOT/project/.env" <<'EOF'
DEBUG=False
ALLOWED_HOSTS=portalcorretor.trade,.portalcorretor.trade,localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=https://portalcorretor.trade,https://*.portalcorretor.trade
POSTGRES_PASSWORD=deploy-test-placeholder
EOF
chmod 600 "$TEMP_ROOT/project/.env"
if output="$(PATH="$TEMP_ROOT/bin:$PATH" "$TEMP_ROOT/project/scripts/deploy.sh" --check 2>&1)"; then
  printf 'A validação deveria rejeitar chaves de credenciais.\n' >&2
  exit 1
fi
[[ "$output" == *"chave não permitida"* ]]
[[ "$output" != *"deploy-test-placeholder"* ]]

printf 'Testes do parser e do modo --check concluídos.\n'
