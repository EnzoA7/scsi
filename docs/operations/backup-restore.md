# Backup e restore

O script `scripts/backup.sh` cria um dump custom-format do PostgreSQL e um arquivo tar.gz do volume de media. Cada execução grava os dois artefatos em um diretório com timestamp UTC e remove, ao final, somente diretórios de backup próprios com idade superior à retenção.

## Criar um backup

Execute no host Docker que acessa o projeto Compose ou o manager Swarm:

```bash
./scripts/backup.sh
```

Configurações opcionais do host:

```bash
BACKUP_DIR=/var/backups/scsi BACKUP_RETENTION_DAYS=30 ./scripts/backup.sh
```

Para Swarm, `STACK_NAME` define o prefixo do serviço (padrão `scsi`) e `MEDIA_VOLUME` pode substituir o volume esperado (`scsi_scsi_media`). `BACKUP_TOOLS_IMAGE` escolhe a imagem efêmera usada para arquivar media. Proteja o diretório de backup: ele contém dados pessoais e documentos privados. O script aplica permissões restritas no diretório e nos arquivos.

Estrutura criada:

```text
backups/
└── scsi-backup-YYYYMMDDTHHMMSSZ/
    ├── database.dump
    └── media.tar.gz
```

O dump e a cópia de media são feitos em sequência, não como snapshot transacional único. Para recuperação com consistência estrita, programe uma janela de manutenção e impeça gravações durante a cópia.

## Restaurar

> **Atenção:** restaurar o banco substitui dados existentes; restaurar media substitui arquivos privados. Faça primeiro um backup do estado atual, confira o timestamp e teste o par de arquivos em ambiente isolado. Não execute os exemplos sem confirmar projeto, serviço, volume e destino.

1. Escolha um diretório `scsi-backup-*` que contenha `database.dump` e `media.tar.gz`; verifique tamanho e integridade dos arquivos.
2. Faça um backup novo do estado atual.
3. Coloque a aplicação e os workers em manutenção para impedir gravações. Mantenha o PostgreSQL ativo. Em Compose, pare `app`, `celery_worker` e `celery_beat`; em Swarm, reduza temporariamente esses serviços após planejar a janela.
4. Restaure o dump no banco correto. `--clean --if-exists` remove objetos existentes antes de recriá-los:

   **Docker Compose** (substitua o caminho pelo arquivo escolhido):

   ```bash
   docker compose exec -T db sh -c \
     'exec pg_restore --clean --if-exists --no-owner --no-acl --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -' \
     < /var/backups/scsi/scsi-backup-YYYYMMDDTHHMMSSZ/database.dump
   ```

   **Docker Swarm**: localize o único container ativo do serviço `scsi_db` no nó que hospeda o banco e passe o dump por stdin:

   ```bash
   docker exec -i <ID_DO_CONTAINER_DB> pg_restore \
     --clean --if-exists --no-owner --no-acl \
     --username scsi --dbname scsi - \
     < /var/backups/scsi/scsi-backup-YYYYMMDDTHHMMSSZ/database.dump
   ```

5. Restaure os arquivos para o volume de media correspondente. O comando de extração substitui arquivos de mesmo caminho, mas não remove arquivos antigos que não estejam no arquivo. Para remover resíduos, faça isso somente depois de validar o backup e o volume de destino, pois a limpeza apaga arquivos:

   ```bash
   docker compose run --rm -T --no-deps --entrypoint sh app -c \
     'find /app/media -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +; tar -xzf - -C /app/media' \
     < /var/backups/scsi/scsi-backup-YYYYMMDDTHHMMSSZ/media.tar.gz
   ```

   Em Swarm, substitua o nome do volume se necessário e execute no nó que hospeda o volume:

   ```bash
   docker run --rm -i --volume scsi_scsi_media:/media busybox:1.36 \
     sh -c 'find /media -mindepth 1 -maxdepth 1 -exec rm -rf {} \;; tar -xzf - -C /media' \
     < /var/backups/scsi/scsi-backup-YYYYMMDDTHHMMSSZ/media.tar.gz
   ```

6. Verifique migrations, login, integridade de anexos e telas principais antes de reabrir o tráfego e os workers. Registre a data do restore e preserve o backup anterior até concluir a validação.

## Limites e segurança

- O arquivo de banco e a media devem permanecer juntos e ter o mesmo timestamp.
- Os backups não são criptografados pelo script. Use armazenamento de backup com acesso restrito e criptografia em repouso conforme a política operacional.
- A rotação automática é por idade (`BACKUP_RETENTION_DAYS`, padrão 30) e se limita aos diretórios com o padrão `scsi-backup-<timestamp>`.
- Nunca envie arquivos de backup para issues, logs ou repositórios.
