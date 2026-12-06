# Arquitetura

## Visão geral

O projeto é uma aplicação Django (`core`) organizada em apps de domínio. O PostgreSQL 18 é o banco principal; Redis atende cache, resultados Celery e streaming; RabbitMQ é o broker Celery. O Docker Compose descreve o ambiente local. A arquitetura de produção prevista no PRD usa Docker Swarm e Traefik.

```mermaid
flowchart LR
    Browser[Navegador] -->|HTTP / SSE| App[Django: core]
    App --> DB[(PostgreSQL 18)]
    App --> Redis[(Redis)]
    App -->|tarefas| Rabbit[RabbitMQ]
    Rabbit --> Worker[Celery worker]
    Worker --> DB
    Worker --> Redis
    Worker --> LLM[OpenCode Go]
    App --> PrivateMedia[(Volume privado de media)]
    Worker --> PrivateMedia
```

O app web não chama o provedor de IA diretamente. Tarefas de IA são executadas pelo Celery; o worker publica os trechos do chat no Redis e a view SSE os retransmite ao navegador.

## Apps de domínio

| App | Responsabilidade |
|---|---|
| `core` | Configurações, URLs e management commands compartilhados. |
| `base` | Models abstratos tenant-aware, anexos privados, notificações, middleware e componentes comuns. |
| `accounts` | Corretoras, usuários autenticados por email e papéis `owner`, `agent` e `producer`. |
| `insurers` / `clients` | Seguradoras, ramos e clientes. |
| `proposals` / `policies` / `coverages` | Propostas, apólices, itens cobertos e coberturas. |
| `claims` / `endorsements` / `renewals` | Sinistros e alterações/renovações de apólices. |
| `partners` / `commissions` | Agentes, produtores, comissões e repasses. |
| `crm` | Pipelines, etapas, negócios e histórico de movimentação. |
| `ai` | Sessões/mensagens de chat, tools tenant-scoped e tarefas de IA. |
| `reports` / `dashboard` | Relatórios, exportações e indicadores por corretora e papel. |

## Isolamento multi-tenant

O sistema usa schema compartilhado no PostgreSQL. Os models de negócio herdam `TenantModel`, que fornece timestamps e FK para `accounts.Brokerage`. `TenantQuerySet.for_user()` aplica a corretora do usuário; alguns domínios restringem ainda mais por responsável, agente ou produtor. As views e permissões também verificam o acesso, e `TenantMiddleware` disponibiliza a corretora corrente na requisição.

```mermaid
flowchart TD
    Request[Requisição autenticada] --> Middleware[TenantMiddleware]
    Middleware --> Role{Papel}
    Role -->|owner| AllTenant[Registros da corretora]
    Role -->|agent| Team[Registros atribuídos à equipe]
    Role -->|producer| Assigned[Registros atribuídos ao produtor]
    AllTenant --> Query[TenantQuerySet.for_user]
    Team --> Query
    Assigned --> Query
    Query --> Permission[Permissão da view / serviço]
    Permission --> Result[Resposta sem dados de outros tenants]
```

Superusuários da plataforma não pertencem a uma corretora. Essa exceção é para operação administrativa da plataforma, não para remover as verificações de autorização das views.

## Arquivos privados

`base.Attachment` associa metadados e arquivo a cliente, proposta, apólice ou sinistro. O storage não gera URL pública. A view de download verifica autenticação, tenant e permissão sobre o objeto relacionado antes de retornar o arquivo.

## Processamento assíncrono

Geração de resumos e respostas de chat não deve bloquear uma view. O request confirma o disparo, o worker executa a tarefa e uma `Notification` informa a conclusão. A resposta de chat é salva como Markdown e renderizada com sanitização.

## Convenções de manutenção

- Mantenha models, migrations e documentação alinhados.
- Para entidades novas, documente o tenant proprietário e as regras de acesso.
- Nunca use SQLite como validação final das migrations ou dos fluxos do projeto; a validação de sprint usa PostgreSQL local.
