# Variáveis de ambiente

O `core/settings.py` carrega o `.env` local, mas esse arquivo é ignorado pelo Git. Use `.env.example` como referência não sensível. Nunca inclua valores reais de senha, tokens ou chaves nesta página, em logs ou em exemplos versionados.

## Configuração não sensível

| Variável | Uso |
|---|---|
| `DEBUG` | Modo de depuração; `True` no desenvolvimento e `False` em produção. |
| `ALLOWED_HOSTS` | Hostnames permitidos, separados por vírgula e sem esquema. |
| `CSRF_TRUSTED_ORIGINS` | Origens confiáveis com esquema, separadas por vírgula. |
| `POSTGRES_HOST`, `POSTGRES_PORT` | Host e porta do PostgreSQL (no Compose: `db:5432`). |
| `POSTGRES_DB`, `POSTGRES_USER` | Nome do banco e usuário da aplicação. |
| `RABBITMQ_HOST`, `RABBITMQ_PORT` | Host e porta do broker Celery. |
| `RABBITMQ_USER`, `RABBITMQ_VHOST` | Usuário e virtual host do RabbitMQ. |
| `CACHE_URL` | URL do backend de cache Redis. |
| `CELERY_RESULT_BACKEND` | URL do backend de resultados Celery. |
| `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL` | Transporte e remetente de emails. |
| `OPENCODE_GO_BASE_URL`, `AI_MODEL_NAME` | API OpenAI-compatible do Go (`https://opencode.ai/inference/go/openai/v1`) e ID do modelo (`mimo-v2.6-flash`). |
| `LETSENCRYPT_EMAIL` | Email de ACME no deploy de produção. |

## Segredos

No desenvolvimento, variáveis de credenciais podem existir apenas no `.env` local. Em produção, o `read_secret()` de `core/settings.py` prioriza o caminho `NOME_FILE` (Docker Secret montado em arquivo) e usa a variável direta apenas como fallback de desenvolvimento.

Segredos abrangem, entre outros, `SECRET_KEY`, `POSTGRES_PASSWORD`, `RABBITMQ_PASSWORD`, `EMAIL_HOST_PASSWORD` e `OPENCODE_GO_API_KEY`. Em produção, use `SECRET_KEY_FILE`, `POSTGRES_PASSWORD_FILE`, `RABBITMQ_PASSWORD_FILE`, `EMAIL_HOST_PASSWORD_FILE` e `OPENCODE_GO_API_KEY_FILE`. O token DNS do Traefik também é montado como Docker Secret.

> Não execute `docker compose config` em um terminal compartilhado: a configuração expandida pode conter valores sensíveis. Para diagnosticar o ambiente, mostre apenas os nomes e valores não sensíveis estritamente necessários.

## Regras de configuração

- `ALLOWED_HOSTS` contém hostnames, não URLs; produção mantém `localhost` e `127.0.0.1` para healthchecks internos.
- `CSRF_TRUSTED_ORIGINS` inclui o esquema da origem.
- Não configure `DATABASE_URL` nem `CELERY_BROKER_URL` manualmente: o projeto monta as conexões por partes.
- Chamadas ao OpenCode Go identificam o cliente como `SCSI/1.0` e enviam um `x-opencode-session` estável por conversa; a chave de API permanece em Docker Secret em produção.
- Use `America/Sao_Paulo`, `pt-br` e datas/valores localizados na interface.
