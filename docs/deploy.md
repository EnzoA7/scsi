# Deploy e execução

## Ambiente local

O ambiente de desenvolvimento usa Docker Compose, `.env` local não versionado e PostgreSQL 18. Configure somente valores de desenvolvimento conforme [Variáveis de ambiente](environment.md). Não copie credenciais de produção para o `.env` local.

```bash
docker compose up --build
```

A aplicação fica disponível em `http://localhost/`; o healthcheck sem autenticação é `http://localhost/health/`. O entrypoint do serviço `app` aguarda o banco, aplica migrations com lock e coleta arquivos estáticos. Os entrypoints do Celery aguardam o banco sem executar migrations.

Comandos comuns:

```bash
docker compose ps
docker compose logs -f app
docker compose run --rm -T app python manage.py check
docker compose run --rm -T app python manage.py load_fake_data
```

`docker compose run` pode iniciar as dependências declaradas pelo serviço. Verifique o estado dos containers antes de executar comandos operacionais.

## Documentação local

Instale as dependências isoladas da documentação e inicie a prévia:

```bash
python -m pip install -r requirements-docs.txt
mkdocs serve
```

Para validar a versão estática:

```bash
mkdocs build --strict
```

O diretório `site/` é artefato gerado e não deve ser editado manualmente.

## Publicação da documentação

Antes da primeira execução, habilite o Pages uma vez em **Settings → Pages → Build and deployment → Source → GitHub Actions**. Essa configuração exige acesso administrativo ao repositório e não pode ser criada pelo `GITHUB_TOKEN` do workflow.

Depois disso, o workflow `.github/workflows/docs.yml` compila e publica o site quando há push para `main` ou execução manual. O endereço final é informado pelo ambiente `github-pages` do workflow. As Actions estão em versões compatíveis com Node 24.

O workflow publica apenas o site MkDocs; não executa deploy da aplicação. Uma compilação local não envia conteúdo para fora do repositório.

## Produção

O deploy de produção usa `docker-stack.yml` em um Docker Swarm na VPS; não use `docker-compose.yml` como configuração de produção. Antes de qualquer publicação, provisionamento ou deploy:

- Crie as redes overlay externas `traefik_public` e `scsi_v1_egress`; `scsi_v1_internal` é criada pelo stack e permanece isolada da internet.
- Crie no Swarm os seis Docker Secrets descritos no PRD. O `.env` da VPS deve conter apenas valores não sensíveis, `DEBUG=False`, hosts/origens HTTPS de produção e permissões `600`.
- Faça login no GHCR com uma credencial de curta duração e permissão somente de leitura na VPS. Não coloque tokens nos argumentos, histórico do shell, `.env` ou arquivos versionados.
- Configure o DNS do domínio no Cloudflare e use modo TLS **Full (strict)** quando o proxy estiver ativo. O token DNS deve ter escopo somente de edição DNS para a zona necessária.

O workflow `.github/workflows/publish-images.yml` constrói e publica as imagens de aplicação e RabbitMQ no GHCR em pushes para `main` e também pode ser iniciado manualmente. Alternativamente, `scripts/deploy.sh` constrói e publica ambas as imagens na própria VPS.

Na VPS, valide os pré-requisitos sem alterar serviços com `./scripts/deploy.sh --check`. Depois, `./scripts/deploy.sh` atualiza a branch `main`, constrói/publica as imagens, aplica o stack com as credenciais de registry e aguarda o rollout. Para reaplicar somente a configuração usando as imagens já publicadas, use `./scripts/deploy.sh --skip-build`. O script recusa `.env` com nomes de segredos, modo de depuração, hosts/origens incompatíveis, redes ausentes ou Secrets inexistentes; nunca use `source .env`.

O stack configura healthchecks, políticas de reinício, limites e reservas de recursos; o app usa duas réplicas com `start-first` e rollback automático. O Traefik usa o provider Swarm do v3, DNS-01 do Let's Encrypt via Cloudflare, certificado wildcard e redirecionamento HTTP→HTTPS. Mantenha a lista de faixas confiáveis do Cloudflare atualizada antes do deploy.

Após o primeiro deploy, confirme os serviços e healthchecks, os seis Secrets, o vhost `scsi` do RabbitMQ, o certificado wildcard e execute o smoke test funcional do Passo 13 do PRD. Essas verificações exigem a VPS real; uma validação local do stack não substitui o go-live.
