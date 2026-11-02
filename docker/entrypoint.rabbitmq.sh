#!/bin/sh
set -eu

secret_file=/run/secrets/scsi_rabbitmq_password
if [ -r "$secret_file" ]; then
    RABBITMQ_DEFAULT_PASS="$(cat "$secret_file")"
    export RABBITMQ_DEFAULT_PASS
elif [ -z "${RABBITMQ_DEFAULT_PASS:-}" ]; then
    echo 'Defina RABBITMQ_DEFAULT_PASS ou monte o secret scsi_rabbitmq_password.' >&2
    exit 1
fi

exec docker-entrypoint.sh "$@"
