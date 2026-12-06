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

O deploy de produção via Docker Swarm é uma sprint separada (Sprint 15 do PRD). Não considere o ambiente local uma configuração de produção. Em produção, `DEBUG=False`, os segredos são fornecidos por Docker Secrets via variáveis `*_FILE` e o deploy deve respeitar as redes, healthchecks e políticas descritas no PRD.
