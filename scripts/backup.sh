#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
BACKUP_DIR="${BACKUP_DIR:-$PROJECT_ROOT/backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-30}"
STACK_NAME="${STACK_NAME:-scsi}"
MEDIA_VOLUME="${MEDIA_VOLUME:-${STACK_NAME}_scsi_media}"
BACKUP_TOOLS_IMAGE="${BACKUP_TOOLS_IMAGE:-busybox:1.36}"

if [[ "$BACKUP_DIR" != /* ]]; then
  BACKUP_DIR="$PROJECT_ROOT/$BACKUP_DIR"
fi

if [[ ! "$RETENTION_DAYS" =~ ^[1-9][0-9]*$ ]]; then
  printf 'BACKUP_RETENTION_DAYS deve ser um inteiro positivo.\n' >&2
  exit 2
fi

if ! command -v docker >/dev/null 2>&1; then
  printf 'Docker não está disponível neste host.\n' >&2
  exit 1
fi

mkdir -p -- "$BACKUP_DIR"
chmod 700 -- "$BACKUP_DIR"
umask 077

timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
destination="$BACKUP_DIR/scsi-backup-$timestamp"
staging_dir="$(mktemp -d "$BACKUP_DIR/.scsi-backup.XXXXXX")"

cleanup() {
  if [[ -n "${staging_dir:-}" && -d "$staging_dir" ]]; then
    rm -rf -- "$staging_dir"
  fi
}
trap cleanup EXIT

compose_db_running=false
if docker compose ps --services --status running 2>/dev/null | grep -Fxq 'db'; then
  compose_db_running=true
fi

if "$compose_db_running"; then
  printf 'Criando dump PostgreSQL pelo serviço Docker Compose...\n'
  docker compose exec -T db sh -c \
    'exec pg_dump --no-owner --no-acl --format=custom --username="$POSTGRES_USER" "$POSTGRES_DB"' \
    > "$staging_dir/database.dump"

  printf 'Arquivando media pelo volume do serviço app...\n'
  docker compose run --rm -T --no-deps --entrypoint python app -c \
    'import sys, tarfile; archive = tarfile.open(fileobj=sys.stdout.buffer, mode="w|gz"); archive.add(sys.argv[1], arcname="."); archive.close()' \
    /app/media \
    > "$staging_dir/media.tar.gz"
else
  db_service="${STACK_NAME}_db"
  if ! docker service inspect "$db_service" >/dev/null 2>&1; then
    printf 'Não encontrei um serviço db ativo no Compose nem o serviço Swarm %s.\n' \
      "$db_service" >&2
    exit 1
  fi

  mapfile -t db_containers < <(
    docker ps \
      --filter "label=com.docker.swarm.service.name=$db_service" \
      --filter status=running \
      --format '{{.ID}}'
  )
  if (( ${#db_containers[@]} != 1 )); then
    printf 'Esperava exatamente um container ativo para %s; encontrei %d.\n' \
      "$db_service" "${#db_containers[@]}" >&2
    exit 1
  fi
  if ! docker volume inspect "$MEDIA_VOLUME" >/dev/null 2>&1; then
    printf 'O volume de media do Swarm não existe neste host: %s\n' \
      "$MEDIA_VOLUME" >&2
    exit 1
  fi

  printf 'Criando dump PostgreSQL do serviço Swarm %s...\n' "$db_service"
  docker exec "${db_containers[0]}" sh -c \
    'exec pg_dump --no-owner --no-acl --format=custom --username="$POSTGRES_USER" "$POSTGRES_DB"' \
    > "$staging_dir/database.dump"

  printf 'Arquivando o volume Swarm %s...\n' "$MEDIA_VOLUME"
  docker run --rm -i \
    --volume "$MEDIA_VOLUME:/media:ro" \
    "$BACKUP_TOOLS_IMAGE" \
    sh -c 'tar -czf - -C /media .' \
    > "$staging_dir/media.tar.gz"
fi

if [[ ! -s "$staging_dir/database.dump" || ! -s "$staging_dir/media.tar.gz" ]]; then
  printf 'O dump do banco ou o arquivo de media ficou vazio; backup cancelado.\n' >&2
  exit 1
fi

chmod 600 -- "$staging_dir/database.dump" "$staging_dir/media.tar.gz"
if [[ -e "$destination" ]]; then
  printf 'O destino do backup já existe: %s\n' "$destination" >&2
  exit 1
fi
mv -- "$staging_dir" "$destination"
staging_dir=""

find "$BACKUP_DIR" \
  -mindepth 1 \
  -maxdepth 1 \
  -type d \
  -name 'scsi-backup-????????T??????Z' \
  -mtime "+$RETENTION_DAYS" \
  -exec rm -rf -- {} +

printf 'Backup concluído: %s\n' "$destination"
