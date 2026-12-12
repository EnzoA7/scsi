# PRD — SCSI: Sistema de Gestão para Corretora de Seguros Inteligente

| | |
|---|---|
| **Produto** | SCSI — Sistema de Gestão para Corretora de Seguros Inteligente |
| **Versão do documento** | 1.0 |
| **Data** | 2026-10-20 |
| **Status** | Aprovado para desenvolvimento |
| **Domínio de produção** | portalcorretor.trade (DNS gerenciado no Cloudflare) |
| **Stack** | Python > 3.13 · Django > 6.0 · LangChain > 1.0 · LangGraph · PostgreSQL · Celery · RabbitMQ · Redis · Traefik · Docker Swarm |

---

## Sumário

1. [Visão geral do produto](#1-visão-geral-do-produto)
2. [Glossário de negócio](#2-glossário-de-negócio)
3. [Personas e jornadas do usuário](#3-personas-e-jornadas-do-usuário)
4. [Requisitos funcionais](#4-requisitos-funcionais)
5. [Requisitos não funcionais](#5-requisitos-não-funcionais)
6. [Modelo de dados](#6-modelo-de-dados)
7. [Arquitetura técnica](#7-arquitetura-técnica)
8. [Multi-tenant e segurança](#8-multi-tenant-e-segurança)
9. [Infraestrutura e deploy](#9-infraestrutura-e-deploy)
10. [Guia de deploy em VPS Ubuntu 26.04 (do zero)](#10-guia-de-deploy-em-vps-ubuntu-2604-do-zero)
11. [Integração de IA](#11-integração-de-ia)
12. [Design system e UI/UX](#12-design-system-e-uiux)
13. [Notificações e UX assíncrona](#13-notificações-e-ux-assíncrona)
14. [Relatórios e dashboard](#14-relatórios-e-dashboard)
15. [Sprints de implementação](#15-sprints-de-implementação)
16. [Apêndice](#16-apêndice)

---

## 1. Visão geral do produto

### 1.1 Objetivo

Plataforma SaaS **multi-tenant** de gestão para corretoras de seguros. Múltiplas corretoras diferentes utilizam a mesma instância do sistema, cada uma com múltiplos usuários, com **isolamento lógico e seguro dos dados** (modelo multi-tenant compartilhado: schema único com campo-chave de tenant, filtros, permissões e middlewares de separação).

O sistema cobre todo o ciclo do negócio: CRM de negociações, propostas, apólices, itens cobertos, sinistros, endossos, renovações, comissionamento com repasses (corretora → agentes → produtores), relatórios, dashboard com métricas e um **agente de IA** (resumos de entidades + chat com streaming), executado em background via Celery.

### 1.2 Público-alvo

- Donos, gerentes e administradores de corretoras de seguros (administradores do tenant);
- Agentes de corretora (pessoas ou empresas parceiras que vendem seguros para a corretora);
- Produtores (corretores finais, que trabalham para um agente ou diretamente para a corretora).

### 1.3 Proposta de valor

- Substituir planilhas e sistemas fragmentados por uma plataforma única, responsiva e com visão 360° da carteira;
- Automatizar o fluxo proposta → apólice, sinistros, endossos, renovações e comissionamento;
- Insights e produtividade com IA (resumos com insights por entidade e chat sobre a base da corretora).

### 1.4 Escopo

**Inclui:** todos os requisitos funcionais FR-01 a FR-26 e não funcionais NFR-01 a NFR-11 deste documento; deploy local com Docker Compose e deploy em produção com Docker Swarm em VPS Ubuntu 26.04; documentação viva em `docs/` servida por MkDocs; carga de dados fakes para demonstrações.

**Não inclui (fora de escopo por definição):** testes automatizados (unitários/integração — decisão explícita do produto); aplicativos móveis nativos; integração com APIs externas de seguradoras; integrações de pagamento.

---

## 2. Glossário de negócio

| PT-BR (interface) | EN (código/identificadores) | Definição |
|---|---|---|
| Corretora (tenant) | brokerage | Empresa de intermediação de seguros; unidade tenant do sistema |
| Apólice | policy | Contrato de seguro efetivado |
| Proposta | proposal | Oferta de seguro antes da efetivação |
| Sinistro | claim | Evento de aviso/garantia sobre um item coberto de uma apólice |
| Endosso | endorsement | Alteração contratual de uma apólice vigente |
| Renovação | renewal | Renovação de uma apólice próxima do fim de vigência |
| Item coberto | covered item | Objeto segurado (automóvel, imóvel, item de frota, viagem, vida etc.) |
| Cobertura | coverage | Cobertura contratada sobre um item coberto |
| Seguradora | insurance company | Companhia que assume o risco |
| Ramo | branch | Linha/segmento do seguro (Auto, Vida, Residencial etc.) |
| Agente | agent | Pessoa ou empresa parceira que vende seguros para a corretora |
| Produtor | producer | Corretor final; pode trabalhar para um agente ou direto para a corretora |
| Comissão | commission | Valor recebido pela corretora |
| Repasse | split / payout | Parte da comissão repassada a agente/produtor |
| Negociação / negócio | deal | Lead/oportunidade acompanhada no CRM |
| Etapa do pipeline | pipeline stage | Estágio do funil do CRM (nome, cor e ordem customizáveis) |
| Funil | funnel | Visualização de negociações por etapa |
| Anexo | attachment | Arquivo anexado a uma entidade |
| Notificação | notification | Aviso in-app para o usuário |
| Resumo com IA | AI summary | Resumo gerado pelo agente de IA e salvo na entidade |

---

## 3. Personas e jornadas do usuário

### 3.1 Personas

| Persona | Papel no sistema (role) | Necessidades principais |
|---|---|---|
| **Dono/Gerente/Administrador** | `owner` | Visão total da corretora: dashboard, relatórios, comissões e repasses, gestão de usuários, pipeline |
| **Agente** | `agent` (pessoa ou empresa parceira) | Acompanhar negócios, propostas e apólices de si e de seus produtores; ver seus repasses |
| **Produtor** | `producer` (corretor final) | Cadastrar clientes, criar negociações, propostas e acompanhar sinistros e comissões próprios |
| **Visitante** | sem conta | Conhecer o sistema na landing page e criar sua conta de corretora |

### 3.2 Jornadas principais

- **J1 — Onboarding:** visitante acessa `https://portalcorretor.trade` → cria conta (dados do usuário + CNPJ e Razão Social obrigatórios da corretora) → tenant criado → login por email → dashboard vazio.
- **J2 — Venda:** produtor cria negócio no CRM (kanban) → move o card pelas etapas → cria proposta com itens cobertos e coberturas → seguradora aprova → botão **"Gerar apólice"** cria a apólice automaticamente → comissão e repasses registrados.
- **J3 — Sinistro:** corretor abre sinistro **sempre sobre um item coberto de uma apólice** → anexa documentos → acompanha status até liquidação.
- **J4 — IA:** usuário abre o detalhe de um cliente → clica **"Resumir com IA"** → botão em loading com aviso de que será notificado → tarefa roda em background (Celery) → resumo com insights é salvo no cadastro → notificação in-app ao concluir.
- **J5 — Renovação:** sistema lista apólices próximas do vencimento → corretor registra a renovação → nova apólice vinculada à anterior.

---

## 4. Requisitos funcionais

> Convenção: **DEVE** = obrigatório · **PODE** = opcional. Todos os FRs são [P0] salvo indicação contrária.

### FR-01 · Plataforma multi-tenant
- Múltiplas corretoras utilizam a mesma instância, com múltiplos usuários em cada corretora.
- Isolamento lógico completo (ver seção 8): nenhuma corretora acessa dados de outra, por UI, admin, APIs, arquivos ou agentes de IA.

### FR-02 · Gestão e cadastro de usuários, autenticação e permissões
- Autenticação pelo **sistema nativo de usuários e autenticação do Django**; **login por email** (não por username).
- Papéis: `owner`, `agent`, `producer` (hierarquia da seção 6.4).
- Matriz de permissões da seção 8.3; gestão de usuários restrita a `owner`.

### FR-03 · Cadastro de clientes
- CRUD completo com busca e filtros; dados cadastrais (pessoa física/jurídica, documentos, contato, endereço, observações); tela de detalhes; campo `ai_summary`.

### FR-04 · Cadastro de seguradoras
- CRUD de companhias (razão social, CNPJ, contato, observações), ativa/inativa.

### FR-05 · Cadastro de ramos
- CRUD de segmentos (Auto, Vida, Residencial, Empresarial, Viagem etc.), ativo/inativo.

### FR-06 · Gestão de propostas de seguro
- CRUD com: cliente, seguradora, ramo, agente/produtor responsáveis, status (`draft`, `submitted`, `approved`, `rejected`, `converted`, `canceled`), prêmio, alíquota de comissão, vigência pretendida, observações, `ai_summary`.
- **Itens cobertos e coberturas** editáveis em formsets (1 proposta → N itens cobertos → N coberturas por item).

### FR-07 · Gestão de apólices de seguro
- CRUD com: número de apólice, vínculo opcional à proposta de origem, cliente, seguradora, ramo, agente/produtor, prêmio, comissão da corretora, vigência, status (`active`, `expired`, `canceled`), `ai_summary`.
- Itens cobertos e coberturas replicados da proposta no momento da geração (FR-08).

### FR-08 · Gerar apólice a partir da proposta
- Botão **"Gerar apólice"** na proposta: cria a apólice automaticamente com base na proposta (dados + itens cobertos + coberturas), marca a proposta como `converted` e redireciona para a apólice criada. Registra comissão da corretora (FR-14).

### FR-09 · Gestão de sinistros
- CRUD com número, status (`open`, `in_analysis`, `approved`, `partial`, `rejected`, `paid`, `closed`), data de ocorrência, descrição, valores estimado/aprovado, `ai_summary`.
- **Um sinistro é SEMPRE aberto sobre um item coberto de uma apólice** (validação no form e no model).

### FR-10 · Anexo de arquivos
- Upload de **diversos formatos** em clientes, propostas, apólices e sinistros.
- Anexos **privados**: servidos apenas por view autenticada que verifica tenant + permissão sobre a entidade (seção 8.4). JAMAIS expostos por URL pública de media.

### FR-11 · Gestão de coberturas e itens cobertos
- Entidades `CoveredItem` (tipo, título, descrição, valor segurado, atributos flexíveis em JSON — placa, endereço, frota, viagem, vida etc.) e `Coverage` (nome, descrição, valor).
- `CoveredItem` vincula-se a **uma proposta OU a uma apólice** (constraint de exatamente-um); 1 proposta/apólice → N itens cobertos.

### FR-12 · Gestão de renovações
- CRUD de renovações sobre apólices (data, nova vigência, novo prêmio, status `pending`/`scheduled`/`done`/`canceled`), com vínculo opcional à nova apólice gerada; listagem de apólices a vencer.

### FR-13 · Gestão de endossos
- CRUD de endossos sobre apólices (número, tipo, data de efetivação, descrição, ajuste de prêmio `premium_delta`).

### FR-14 · Gestão de agentes, produtores e comissões (com repasses)
- CRUD de **Agentes** (pessoa ou empresa parceira) e **Produtores** (trabalham para um agente — 1 agente → N produtores — ou direto para a corretora).
- Comissionamento: **comissão recebida pela corretora** em cada apólice + **repasses** para agente e produtor (percentual e valor por nível), com status (`pending`/`paid`) e data de pagamento.
- Telas e relatórios de comissões por nível: corretora, agentes e produtores (seção 14).

### FR-15 · Painel CRM (grid e kanban)
- Controle das negociações (deals) com cliente, seguradora/ramo, responsáveis, valor estimado e data de fechamento prevista.
- **Pipeline personalizável por corretora:** etapas com **nome, cor e ordem** customizáveis (CRUD de etapas); pipeline padrão criado no onboarding.
- **Kanban com cards arrastáveis entre etapas** (drag and drop persistindo etapa e posição) e **visão grid** com filtros; campo `ai_summary` no negócio.

### FR-16 · Relatórios de gestão e carteira
- **Menu e tela dedicados** a relatórios (seção 14.1) com filtros (período, seguradora, ramo, agente, produtor, status).
- **Exportação em PDF e CSV** em todos os relatórios (ReportLab para PDF; PyPDF para operações de PDF; CSV nativo).

### FR-17 · Dashboard completo
- Visão geral e métricas da corretora: carteira de clientes, apólices, seguradoras, prêmios, comissões, sinistros e insights.
- **Diversos gráficos**, incluindo **gráfico de funil de negociações/leads em forma de funil com níveis** (uma barra por etapa do pipeline, com contagem e taxa de conversão).

### FR-18 · Painel de admin do Django
- Gestão de **todas** as entidades no admin, **com filtros** e escopo do tenant (seção 8.2); `dj-celery-panel` para visualização das tasks do Celery.

### FR-19 · Landing page pública
- Na **raiz do sistema** (`https://portalcorretor.trade`): apresentação do sistema + acesso para **criar conta** e/ou **fazer login**.

### FR-20 · Tela de criar conta
- O usuário se registra e informa os dados da sua corretora: **CNPJ e Razão Social obrigatórios**; demais dados de cadastro opcionais.
- Cria, em transação, o tenant (Brokerage) + usuário `owner`.

### FR-21 · Recuperação de senha
- Fluxo **nativo do Django** (password reset) com disparo de email pelo backend de email do Django configurado no `.env` → `settings.py`; templates em PT-BR conforme o design system.

### FR-22 · Agente de IA — "Resumir com IA"
- Botão **"Resumir com IA"** nas telas de detalhes de **cliente, apólice, sinistro, proposta e negociação**.
- O clique dispara **tarefa assíncrona (Celery)**; o agente (LangChain/LangGraph) usa **tools de acesso à base de dados** para buscar **todos os registros relacionados** àquela entidade (sempre filtrados pelo tenant), gera **resumo com insights** e **salva em campo de texto** (`ai_summary`) no cadastro da entidade; ao finalizar, cria notificação in-app (seção 13).
- UX não bloqueante (NFR-04).

### FR-23 · Tela de chat com o agente de IA
- Acesso pelo **menu lateral**; usuário cria e gerencia **sessões de chat salvas por usuário**.
- O agente tem **tools de acesso a toda a base de dados da corretora do usuário** (tenant-scoped) e responde com base nesses dados.
- **Resposta com efeito stream (streaming)**; conteúdo da IA em **Markdown**; template adaptado para **renderizar Markdown em HTML** (seção 11.6).

### FR-24 · Notificações in-app
- Quando uma tarefa em background finaliza (ex.: resumo de IA), o usuário recebe **notificação na interface** (seção 13).

### FR-25 · Carga de dados fakes para demonstrações
- Management command de carga inicial de dados fakes cobrindo **múltiplos cenários e use cases**, com **diversas datas diferentes** (histórico de 24 meses para gráficos e funil realistas), múltiplas corretoras, pipeline com negócios em várias etapas, comissões, sinistros, endossos, renovações, anexos, sessões de chat e notificações.

### FR-26 · Documentação viva
- Pasta `docs/` com **toda a documentação sempre atualizada**, servida online por **MkDocs** com **suporte a renderização de Mermaid** (seção 7.7).

---

## 5. Requisitos não funcionais

| ID | Requisito | Critério de aceitação |
|---|---|---|
| NFR-01 | **Responsividade**: funcionar corretamente em dispositivos de todos os tamanhos e dimensões de telas | Layouts fluidos em 360px → 1920px+; sem scroll horizontal; tabelas adaptáveis |
| NFR-02 | **Segurança**: não expor dados sensíveis; rotas fechadas; permissões + filtros multi-tenant; anexos/media visíveis apenas a usuários com permissão, nunca expostos publicamente | 100% das views protegidas (exceto landing/login/signup/health); URL de media pública retorna 404/403; cross-tenant retorna 404 |
| NFR-03 | **UI/UX excelente**: aderência rigorosa ao design system; jornadas fluidas; bom contraste fonte/fundo; modos light/dark | Auditoria visual contra os arquivos do design system; contraste AA (WCAG) |
| NFR-04 | **UX de tarefas em background**: loading no botão + aviso de que o usuário será notificado; **nunca bloqueante**; notificação na interface ao concluir | Nenhuma view espera tarefa Celery; feedback imediato ao clicar |
| NFR-05 | **Desempenho**: ótimo desempenho de filtros, telas e processos; nada bloqueante | Consultas com índices por tenant; paginação em todas as listas; tarefas pesadas sempre em Celery |
| NFR-06 | **Resiliência do Swarm**: `restart_policy` (`on-failure` com `delay`, `max_attempts`, `window`) e `limits`/`reservations` de CPU e memória em todos os serviços | Nenhum serviço sem restart_policy e resource limits no `docker-stack.yml` |
| NFR-07 | **Zero-downtime** na atualização do app: `update_config` com `order: start-first` e `failure_action: rollback` | Réplica nova saudável sobe antes de derrubar a antiga; rollback automático se healthcheck falhar |
| NFR-08 | **Subida ordenada e autorrecuperável**: nenhum crash-loop por dependência não pronta (banco/broker) | `wait_for_db` em todos os entrypoints + healthchecks com `start_period` + restart_policy com delay |
| NFR-09 | **Menor privilégio de rede**: 3 redes conforme seção 9.2; Celery com saída à internet via `scsi_v1_egress` e **JAMAIS** em `traefik_public` | Associação serviço↔rede idêntica à tabela da seção 9.2 |
| NFR-10 | **Staticfiles resilientes**: `collectstatic --clear` no entrypoint do app | `FileNotFoundError` de hashes obsoletos do WhiteNoise `CompressedStaticFilesStorage` impossível em redeploys; STATIC_ROOT limpo a cada início |
| NFR-11 | **Segredos protegidos**: todos os segredos de produção (token Cloudflare, senhas de banco/broker/SMTP, `SECRET_KEY` e chave OpenCode Go) exclusivamente em Docker Secrets — jamais em texto claro em arquivos versionados ou no `.env` | `docker service inspect` dos serviços não expõe segredo algum; `.env` de produção sem segredos; `git grep` não encontra segredo |

---

## 6. Modelo de dados

### 6.1 Convenções (obrigatórias)

- **Toda** model tem `created_at` (`auto_now_add=True`) e `updated_at` (`auto_now=True`).
- **Toda** model de negócio tem FK de tenant `brokerage` (`accounts.Brokerage`).
- Models em inglês (glossário da seção 2); labels/verbose names em PT-BR.
- Decimais monetários: `DecimalField(max_digits=14, decimal_places=2)`; percentuais: `max_digits=5, decimal_places=2`.
- Chaves estrangeiras de negócio: `on_delete=PROTECT` (apólices protegem clientes/seguradoras etc.).
- Apps Django (todos na raiz do projeto): `core` (projeto/config), `base` (recursos compartilhados), `accounts`, `clients`, `insurers`, `coverages`, `proposals`, `policies`, `claims`, `endorsements`, `renewals`, `partners`, `commissions`, `crm`, `ai`, `reports`, `dashboard`.

### 6.2 Entidades por app

| App | Models | Observações |
|---|---|---|
| `accounts` | `Brokerage`, `User` | `User`: email como `USERNAME_FIELD`; `role` (`owner`/`agent`/`producer`) |
| `base` | `Attachment`, `Notification` | `Attachment`: GenericForeignKey (clientes, propostas, apólices, sinistros); `Notification`: por usuário |
| `clients` | `Client` | `ai_summary` (TextField, blank) |
| `insurers` | `InsuranceCompany`, `Branch` | Catálogos do tenant |
| `coverages` | `CoveredItem`, `Coverage` | `CoveredItem` → proposta OU apólice (exatamente um) |
| `proposals` | `Proposal` | `ai_summary`; origem do deal opcional |
| `policies` | `Policy` | `ai_summary`; `proposal` (origem, nullable) |
| `claims` | `Claim` | `policy` + `covered_item` (validação de pertencimento); `ai_summary` |
| `endorsements` | `Endorsement` | sobre `Policy` |
| `renewals` | `Renewal` | sobre `Policy`; `generated_policy` nullable |
| `partners` | `Agent`, `Producer` | `Agent.user`/`Producer.user` OneToOne nullable |
| `commissions` | `Commission`, `CommissionSplit` | Split por nível (agente/produtor) |
| `crm` | `Pipeline`, `PipelineStage`, `Deal` | Etapa: nome, cor (hex), ordem; `Deal.ai_summary` |
| `ai` | `ChatSession`, `ChatMessage` | Sessões por usuário; papel `user`/`assistant`; conteúdo Markdown |

### 6.3 Campos-chave (resumo)

- **Brokerage:** `name` (razão social, obrigatório), `cnpj` (único, obrigatório), `trade_name`, `email`, `phone`, endereço, `is_active`.
- **User:** `email` (único), `full_name`, `brokerage` (FK), `role`, `is_active`, `is_staff` (staff = acesso ao admin escopado ao tenant).
- **Client:** `client_type` (`individual`/`company`), `name`, `document`, `email`, `phone`, `birthdate`, endereço, `notes`, `ai_summary`.
- **Proposal:** `number` (auto), `client`, `insurance_company`, `branch`, `agent?`, `producer?`, `deal?`, `status`, `base_premium`, `commission_rate`, `start_date?`, `end_date?`, `notes`, `ai_summary`.
- **Policy:** `number` (único por corretora), `proposal?`, `client`, `insurance_company`, `branch`, `agent?`, `producer?`, `premium`, `commission_rate`, `commission_amount`, `status`, `start_date`, `end_date`, `ai_summary`.
- **CoveredItem:** `proposal?`, `policy?`, `item_type` (`vehicle`/`real_estate`/`fleet`/`travel`/`life`/`other`), `title`, `description`, `insured_value`, `attributes` (JSONField) + `CheckConstraint`: exatamente um de `proposal`/`policy`.
- **Coverage:** `covered_item`, `name`, `description`, `insured_amount`.
- **Claim:** `number`, `policy`, `covered_item`, `status`, `occurrence_date`, `reported_at`, `description`, `estimated_amount`, `approved_amount?`, `ai_summary`.
- **Endorsement:** `number`, `policy`, `kind`, `effective_date`, `description`, `premium_delta`.
- **Renewal:** `policy`, `renewal_date`, `new_end_date`, `new_premium`, `status`, `notes`, `generated_policy?`.
- **Agent:** `name`, `is_company`, `document`, `email`, `phone`, `commission_percent`, `user?`, `is_active`.
- **Producer:** `agent?` (se trabalhar para um agente), `name`, `document`, `email`, `phone`, `commission_percent`, `user?`, `is_active`.
- **Pipeline:** `name`, `is_default` (um padrão por corretora). **PipelineStage:** `pipeline`, `name`, `color` (hex), `order`, `is_won`, `is_lost`.
- **Deal:** `client?`, `title`, `stage`, `position` (ordenação no kanban), `insurance_company?`, `branch?`, `agent?`, `producer?`, `value` (prêmio estimado), `expected_close_date?`, `description`, `ai_summary`.
- **Commission:** `policy`, `total_amount`, `base_amount`, `status`, `paid_at?`. **CommissionSplit:** `commission`, `party_type` (`agent`/`producer`), `agent?`, `producer?`, `percent`, `amount`, `status`, `paid_at?`.
- **Attachment:** `content_type`/`object_id` (GenericFK), `file` (upload privado), `original_name`, `file_size`, `uploaded_by`, `brokerage`.
- **Notification:** `user`, `title`, `message`, `url`, `read_at?`.
- **ChatSession:** `user`, `title`. **ChatMessage:** `session`, `role`, `content` (Markdown).

### 6.4 Hierarquia comercial e comissionamento

- Corretora → **Dono/Gerente/Administrador** (`owner`): administração total do tenant.
- Corretora → N **Agentes** (`agent`): pessoa **ou** empresa parceira que vende seguros para a corretora.
- Agente → N **Produtores** (`producer`): corretor final; pode trabalhar para um agente **ou** diretamente para a corretora.
- A **comissão é paga para a corretora**, que **repassa** parte para agentes e produtores: `Commission` (corretora, por apólice) → `CommissionSplit` (agente/produtor, % e valor).

### 6.5 Diagrama entidade-relacionamento

```mermaid
erDiagram
    %% Todas as entidades de negocio possuem brokerage (FK tenant) e created_at/updated_at.
    BROKERAGE ||--o{ USER : "possui"
    USER ||--o| AGENT : "opcionalmente e"
    USER ||--o| PRODUCER : "opcionalmente e"
    BROKERAGE ||--o{ CLIENT : "possui"
    BROKERAGE ||--o{ INSURANCE_COMPANY : "possui"
    BROKERAGE ||--o{ BRANCH : "possui"
    BROKERAGE ||--o{ AGENT : "possui"
    BROKERAGE ||--o{ PRODUCER : "possui"
    AGENT ||--o{ PRODUCER : "1 agente tem N produtores"
    CLIENT ||--o{ PROPOSAL : "recebe"
    INSURANCE_COMPANY ||--o{ PROPOSAL : "cotada em"
    BRANCH ||--o{ PROPOSAL : "classificada em"
    AGENT ||--o{ PROPOSAL : "responsavel por"
    PRODUCER ||--o{ PROPOSAL : "responsavel por"
    PROPOSAL ||--o{ COVERED_ITEM : "inclui"
    COVERED_ITEM ||--o{ COVERAGE : "contrata"
    PROPOSAL ||--o| POLICY : "gera apolice"
    CLIENT ||--o{ POLICY : "contrata"
    INSURANCE_COMPANY ||--o{ POLICY : "emite"
    BRANCH ||--o{ POLICY : "classificada em"
    AGENT ||--o{ POLICY : "responsavel por"
    PRODUCER ||--o{ POLICY : "responsavel por"
    POLICY ||--o{ COVERED_ITEM : "inclui"
    POLICY ||--o{ CLAIM : "origina"
    COVERED_ITEM ||--o{ CLAIM : "sempre sobre item coberto"
    POLICY ||--o{ ENDORSEMENT : "altera"
    POLICY ||--o{ RENEWAL : "renova"
    RENEWAL |o--o| POLICY : "gera nova apolice"
    POLICY ||--o{ COMMISSION : "gera comissao"
    COMMISSION ||--o{ COMMISSION_SPLIT : "repassa"
    AGENT ||--o{ COMMISSION_SPLIT : "recebe"
    PRODUCER ||--o{ COMMISSION_SPLIT : "recebe"
    BROKERAGE ||--o{ PIPELINE : "possui"
    PIPELINE ||--o{ PIPELINE_STAGE : "compoe"
    CLIENT ||--o{ DEAL : "oportunidade"
    AGENT ||--o{ DEAL : "responsavel por"
    PRODUCER ||--o{ DEAL : "responsavel por"
    PIPELINE_STAGE ||--o{ DEAL : "situado em"
    DEAL |o--o| PROPOSAL : "converte-se em"
    USER ||--o{ CHAT_SESSION : "cria"
    CHAT_SESSION ||--o{ CHAT_MESSAGE : "contem"
    USER ||--o{ NOTIFICATION : "recebe"
    %% ATTACHMENT usa GenericForeignKey para clientes, propostas, apolices e sinistros.

    BROKERAGE {
        int id PK
        string name "razao social, obrigatorio"
        string cnpj "unico, obrigatorio"
        bool is_active
    }
    USER {
        int id PK
        string email "USERNAME_FIELD, unico"
        string full_name
        int brokerage_id FK
        string role "owner|agent|producer"
    }
    CLIENT {
        int id PK
        string name
        string document
        text ai_summary
    }
    INSURANCE_COMPANY {
        int id PK
        string name
        string cnpj
    }
    BRANCH {
        int id PK
        string name
        bool is_active
    }
    PROPOSAL {
        int id PK
        string number
        string status "draft|submitted|approved|rejected|converted|canceled"
        decimal base_premium
        text ai_summary
    }
    POLICY {
        int id PK
        string number "unico por corretora"
        string status "active|expired|canceled"
        decimal premium
        decimal commission_amount
        text ai_summary
    }
    COVERED_ITEM {
        int id PK
        int proposal_id FK "nullable"
        int policy_id FK "nullable"
        string item_type "vehicle|real_estate|fleet|travel|life|other"
        string title
        decimal insured_value
        json attributes
    }
    COVERAGE {
        int id PK
        int covered_item_id FK
        string name
        decimal insured_amount
    }
    CLAIM {
        int id PK
        string number
        int policy_id FK
        int covered_item_id FK
        string status "open|in_analysis|approved|partial|rejected|paid|closed"
        text ai_summary
    }
    ENDORSEMENT {
        int id PK
        int policy_id FK
        string number
        decimal premium_delta
    }
    RENEWAL {
        int id PK
        int policy_id FK
        string status "pending|scheduled|done|canceled"
        decimal new_premium
    }
    AGENT {
        int id PK
        bool is_company
        decimal commission_percent
    }
    PRODUCER {
        int id PK
        int agent_id FK "nullable"
        decimal commission_percent
    }
    PIPELINE {
        int id PK
        string name
        bool is_default
    }
    PIPELINE_STAGE {
        int id PK
        int pipeline_id FK
        string name
        string color "hex"
        int order
        bool is_won
        bool is_lost
    }
    DEAL {
        int id PK
        string title
        int stage_id FK
        int position
        decimal value
        text ai_summary
    }
    COMMISSION {
        int id PK
        int policy_id FK
        decimal total_amount
    }
    COMMISSION_SPLIT {
        int id PK
        int commission_id FK
        string party_type "agent|producer"
        decimal percent
        decimal amount
    }
    ATTACHMENT {
        int id PK
        int content_type_id FK "generico"
        string object_id "generico"
        string file "privado"
        int uploaded_by_id FK
    }
    NOTIFICATION {
        int id PK
        int user_id FK
        string title
        datetime read_at
    }
    CHAT_SESSION {
        int id PK
        int user_id FK
        string title
    }
    CHAT_MESSAGE {
        int id PK
        int session_id FK
        string role "user|assistant"
        text content "markdown"
    }
```

---

## 7. Arquitetura técnica

### 7.1 Visão geral

- **Django > 6.0** (Python > 3.13), projeto `core` com **um único `settings.py`**; apps de domínio na raiz (seção 6.1).
- **Autenticação nativa** do Django com `AUTH_USER_MODEL = 'accounts.User'` (login por email).
- **Celery** integrado ao Django (broker **RabbitMQ**; result backend **Redis**, que também é cache do app); **dj-celery-panel** no admin.
- **Email** nativo do Django (`django.core.mail.backends.smtp.EmailBackend` em produção; console em dev); dados não sensíveis no `.env`, senha SMTP via Docker Secret.
- **WhiteNoise** (`CompressedStaticFilesStorage`) para staticfiles atrás do Traefik.
- **IA:** LangChain > 1.0 + LangGraph; LLM **MiMo-V2.6-Flash via OpenCode Go**; processamento pesado **sempre via Celery** (seção 11).
- **Relatórios:** ReportLab (PDF) + PyPDF (manipulação de PDF) + CSV nativo.

### 7.2 Projeto e settings (trecho de referência — `core/settings.py`)

```python
from pathlib import Path
from urllib.parse import quote

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, False),
)
environ.Env.read_env(BASE_DIR / '.env')


def read_secret(name):
    '''Docker Secret via <VAR>_FILE (producao); em dev, variavel direta.'''
    file_path = env(f'{name}_FILE', default=None)
    if file_path:
        return Path(file_path).read_text().strip()
    return env(name, default='')


SECRET_KEY = read_secret('SECRET_KEY')
DEBUG = env('DEBUG')

# Listas separadas por virgula (django-environ) — padrao exato no Apêndice A
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS')
CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS')

AUTH_USER_MODEL = 'accounts.User'

# Banco: partes nao secretas no .env; senha via Docker Secret (producao)
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': env('POSTGRES_DB'),
        'USER': env('POSTGRES_USER'),
        'PASSWORD': read_secret('POSTGRES_PASSWORD'),
        'HOST': env('POSTGRES_HOST'),
        'PORT': env('POSTGRES_PORT'),
    },
}

CACHES = {
    'default': env.cache('CACHE_URL'),
}

# Celery — broker RabbitMQ (senha via secret, escapada na URL), result backend Redis
CELERY_BROKER_URL = 'amqp://{}:{}@{}:{}/{}'.format(
    quote(env('RABBITMQ_USER'), safe=''),
    quote(read_secret('RABBITMQ_PASSWORD'), safe=''),
    env('RABBITMQ_HOST'),
    env('RABBITMQ_PORT'),
    env('RABBITMQ_VHOST'),
)
CELERY_RESULT_BACKEND = env('CELERY_RESULT_BACKEND')
CELERY_TASK_TRACK_STARTED = True

LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Sao_Paulo'
USE_I18N = True
USE_TZ = True

STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage'},
}

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Email (SMTP) — senha via Docker Secret (producao)
EMAIL_HOST = env('EMAIL_HOST', default='localhost')
EMAIL_PORT = env.int('EMAIL_PORT', default=587)
EMAIL_HOST_USER = env('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = read_secret('EMAIL_HOST_PASSWORD')
EMAIL_USE_TLS = env.bool('EMAIL_USE_TLS', default=True)
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL', default='webmaster@localhost')

# Agentes de IA — OpenCode Go (chave via Docker Secret em producao)
OPENCODE_GO_BASE_URL = env('OPENCODE_GO_BASE_URL')
OPENCODE_GO_API_KEY = read_secret('OPENCODE_GO_API_KEY')
AI_MODEL_NAME = env('AI_MODEL_NAME', default='mimo-v2.6-flash')

# Producao: TLS terminado no Traefik (HTTP interno + X-Forwarded-Proto)
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_REDIRECT_EXEMPT = [r'^health/$']
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
```

### 7.3 URLs (visão geral de rotas)

| Rota | View (CBV) | Acesso |
|---|---|---|
| `/` | `base.LandingView` | público |
| `/health/` | `base.HealthView` | público, sem DB |
| `/accounts/signup` · `/accounts/login` · `/accounts/password_reset/...` | accounts (nativo + custom) | público |
| `/dashboard/` | `dashboard.DashboardView` | autenticado |
| `/clients/`, `/clients/<pk>/` | clients CBVs | autenticado (escopo de role) |
| `/insurers/`, `/branches/` | insurers CBVs | autenticado |
| `/proposals/`, `/proposals/<pk>/generate-policy/` | proposals CBVs | autenticado |
| `/policies/`, `/policies/<pk>/` | policies CBVs | autenticado |
| `/claims/`, `/endorsements/`, `/renewals/` | apps correspondentes | autenticado |
| `/partners/agents/`, `/partners/producers/` | partners CBVs | autenticado |
| `/commissions/` | commissions CBVs | autenticado |
| `/crm/`, `/crm/grid/`, `/crm/pipelines/` | crm CBVs | autenticado |
| `/crm/api/deals/<pk>/move/` | `crm.DealMoveView` (AJAX, POST) | autenticado |
| `/reports/` | reports CBVs | autenticado |
| `/ai/chat/`, `/ai/chat/sessions/<pk>/` | ai CBVs + SSE | autenticado |
| `/attachments/<pk>/download/` | `base.AttachmentDownloadView` | autenticado + permissão |
| `/admin/` | Django admin + `dj-celery-panel` | staff do tenant |

### 7.4 Middleware de tenant e queryset base

- `base.middleware.TenantMiddleware`: define `request.tenant` a partir de `request.user.brokerage`; usuários sem corretora (superuser da plataforma) têm acesso global.
- `base.models.TenantQuerySet`/`TenantManager`: `for_user(user)` filtra `brokerage=user.brokerage` automaticamente.
- `base.admin.TenantModelAdmin`: `get_queryset` escopado ao tenant + `list_filter` por corretora (staff do tenant nunca vê dados de outra corretora).

### 7.5 Ciclo de vida dos serviços (entrypoints)

- **`wait_for_db`** (management command, `core`): aguarda o PostgreSQL responder (deadline + sleep) — usado em **todos** os entrypoints; garante ordem de subida sem `depends_on` (que o Swarm ignora em runtime).
- **`migrate_safely`** (management command, `core`): envolve `migrate` com **advisory lock do PostgreSQL** — apenas uma réplica migra por vez (seguro com múltiplas réplicas do app).

```python
# core/management/commands/migrate_safely.py (trecho)
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import connection

LOCK_KEY = 74200

class Command(BaseCommand):
    help = 'Aplica migrations com advisory lock do PostgreSQL.'

    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_lock(%s)', [LOCK_KEY])
            try:
                call_command('migrate', interactive=False)
            finally:
                cursor.execute('SELECT pg_advisory_unlock(%s)', [LOCK_KEY])
```

- **Entrypoint do app** (`docker/entrypoint.app.sh`): `wait_for_db` → `migrate_safely` → **`collectstatic --clear --noinput`** → `exec "$@"` (gunicorn).
- **Entrypoint do Celery** (`docker/entrypoint.celery.sh`): **apenas** `wait_for_db` → `exec "$@"`. **NÃO** roda migrations nem collectstatic.
- Os entrypoints **não manipulam segredos**: quem lê os Docker Secrets é o `settings.py`, via `read_secret` (`*_FILE`, seção 7.2).
- O `collectstatic` usa **sempre** a flag `--clear` (NFR-10): limpa STATIC_ROOT antes de recriar, evitando `FileNotFoundError` de hashes obsoletos do WhiteNoise `CompressedStaticFilesStorage` em redeploys.

### 7.6 Health check da aplicação

```python
# base/views.py
from django.http import JsonResponse
from django.views import View

class HealthView(View):
    def get(self, request):
        # Leve: 200 SEM acessar o banco e SEM exigir autenticacao.
        return JsonResponse({'status': 'ok'})
```

Rota `/health/` em `core/urls.py`; isenta de HTTPS redirect via `SECURE_REDIRECT_EXEMPT = [r'^health/$']`; usada pelo HEALTHCHECK do container e pelo healthcheck do load balancer do Traefik.

### 7.7 Documentação (docs/ + MkDocs)

- `docs/` com a documentação sempre atualizada: arquitetura, deploy, variáveis de ambiente, design system, modelo de dados, guias de uso; diagramas em **Mermaid**.
- `mkdocs.yml` com Material for MkDocs + Mermaid:

```yaml
site_name: SCSI
theme:
  name: material
markdown_extensions:
  - pymdownx.superfences:
      custom_fences:
        - name: mermaid
          class: mermaid
          format: !!python/name:pymdownx.superfences.fence_code_format
```

---

## 8. Multi-tenant e segurança

### 8.1 Modelo multi-tenant (compartilhado / shared schema)

- **Um único banco** PostgreSQL; toda entidade de negócio tem FK `brokerage`.
- Separação por: **campo-chave nos models** (FK tenant) + **filtros** (`TenantQuerySet.for_user`) + **permissões** (matriz 8.3) + **middlewares** (`TenantMiddleware`).
- Landing/registro público cria tenants novos; superuser da plataforma (is_superuser, sem corretora) é o único acesso cross-tenant, para operação da plataforma.

### 8.2 Admin do Django (FR-18)

- Todos os models registrados no admin, com **filtros** (`list_filter`, `search_fields`), escopados por `TenantModelAdmin` — staff de um tenant vê **apenas** dados da sua corretora, incluindo `dj-celery-panel`.

### 8.3 Matriz de permissões (resumo)

| Recurso | owner | agent | producer |
|---|---|---|---|
| Usuários da corretora | CRUD | — | — |
| Clientes / Catálogos | CRUD total | leitura + CRUD nos seus | CRUD nos seus |
| Propostas / Apólices | total | seus + dos seus produtores | seus |
| Sinistros / Endossos / Renovações | total | relacionados a ele/produtores | seus |
| Comissões e repasses | total (corretora + todos) | seus repasses + dos seus produtores | seus |
| CRM (deals) | total | seus + dos seus produtores | seus |
| Relatórios / Dashboard | total | escopo acima | escopo acima |
| IA (resumos/chat) | sim | sim | sim (sempre tenant-scoped) |

### 8.4 Proteção de media e anexos (FR-10, NFR-02)

- Arquivos ficam em storage privado (`MEDIA_ROOT`, volume `scsi_media`); **sem** servir por rota pública.
- Download **somente** via `base.AttachmentDownloadView` (autenticada): verifica tenant do anexo == tenant do usuário **e** permissão sobre a entidade anexada (cliente/proposta/apólice/sinistro); responde `FileResponse`.
- Middleware reforça: request de arquivo sem usuário autenticado → 403/404 (nunca 200 anônimo).
- Listagem de media por usuário sem permissão sobre o objeto → 404.

### 8.5 Endurecimento (produção)

- `SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')` (TLS terminado no Traefik) + `SECURE_REDIRECT_EXEMPT` para `/health/` — evita loop de redirect atrás do proxy.
- Cookies `SESSION_COOKIE_SECURE`/`CSRF_COOKIE_SECURE`; `DEBUG=False`.
- `ALLOWED_HOSTS`/`CSRF_TRUSTED_ORIGINS` validados pelo Django (padrões exatos no Apêndice A).
- Segredos: exclusivamente Docker Secrets em produção (NFR-11) — o `.env` gitignored da VPS contém apenas valores não sensíveis; backups com rotação (`scripts/backup.sh`).

---

## 9. Infraestrutura e deploy

### 9.1 Serviços

| Serviço | Imagem | Função | Redes |
|---|---|---|---|
| `traefik` | `traefik:v3.8.2` | web server / load balancer, TLS wildcard | `traefik_public` |
| `app` | `ghcr.io/enzoa7/scsi` | Django (gunicorn), 2 réplicas | `traefik_public`, `scsi_v1_internal` |
| `db` | `postgres:18` | PostgreSQL do app | `scsi_v1_internal` |
| `redis` | `redis:8-alpine` | result backend Celery + cache do app | `scsi_v1_internal` |
| `rabbitmq` | `ghcr.io/enzoa7/scsi-rabbitmq` (imagem própria sobre `rabbitmq:4.1-management`) | broker Celery | `scsi_v1_internal` |
| `celery_worker` | `ghcr.io/enzoa7/scsi` | tasks assíncronas (IA, etc.) | `scsi_v1_internal`, `scsi_v1_egress` |
| `celery_beat` | `ghcr.io/enzoa7/scsi` | agendador | `scsi_v1_internal`, `scsi_v1_egress` |

**Volumes nomeados (persistência):** `scsi_postgres_data` (Postgres 18+: montado em `/var/lib/postgresql`, PGDATA `/var/lib/postgresql/18/docker`), `scsi_redis_data`, `scsi_rabbitmq_data`, `scsi_media`, `scsi_static`, `scsi_letsencrypt` (certificados Let's Encrypt).

### 9.2 Topologia de redes (fonte única de verdade)

| Rede | Tipo | Acesso | Serviços |
|---|---|---|---|
| `traefik_public` | overlay, **external**, compartilhada | internet + tráfego HTTP externo | `traefik`, `app` |
| `scsi_v1_internal` | overlay, **internal: true** (declarada no stack) | sem internet | `app`, `db`, `redis`, `rabbitmq`, `celery_worker`, `celery_beat` |
| `scsi_v1_egress` | overlay (sem internal), **external** (criada antes do deploy) | internet, sem Traefik | `celery_worker`, `celery_beat` |

**Regras invioláveis:**
- `celery_worker`/`celery_beat` precisam **resolver DNS e acessar APIs externas** (OpenCode Go) → por isso estão em `scsi_v1_egress` + `scsi_v1_internal`; **JAMAIS** em `traefik_public` (não recebem tráfego HTTP).
- Serviços puramente internos (`db`, `redis`, `rabbitmq`) ficam **apenas** em `scsi_v1_internal`.
- Princípio do **menor privilégio**: cada serviço acessa apenas o que precisa.

### 9.3 Diagrama de arquitetura/deployment

```mermaid
flowchart LR
    users((Usuarios)) --> cf[Cloudflare DNS+Proxy]
    cf -->|https 443| traefik

    subgraph swarm [Docker Swarm — VPS Ubuntu 26.04]
        traefik[Traefik]
        app1[app replica 1]
        app2[app replica 2]
        db[(PostgreSQL)]
        redis[(Redis)]
        rabbitmq{{RabbitMQ}}
        worker[Celery Worker]
        beat[Celery Beat]

        traefik -->|traefik_public| app1
        traefik -->|traefik_public| app2
        app1 <-->|scsi_v1_internal| db
        app1 <-->|scsi_v1_internal| redis
        app1 -->|scsi_v1_internal| rabbitmq
        app2 <-->|scsi_v1_internal| db
        app2 <-->|scsi_v1_internal| redis
        rabbitmq -->|scsi_v1_internal| worker
        rabbitmq -->|scsi_v1_internal| beat
        worker <-->|scsi_v1_internal| db
        worker <-->|scsi_v1_internal| redis
    end

    worker -->|scsi_v1_egress — API LLM| llm[OpenCode Go — MiMo-V2.6-Flash]
    beat -->|scsi_v1_egress| llm

    subgraph volumes [Volumes nomeados]
        v1[(scsi_postgres_data)]
        v2[(scsi_redis_data)]
        v3[(scsi_rabbitmq_data)]
        v4[(scsi_media)]
        v5[(scsi_static)]
        v6[(scsi_letsencrypt)]
    end

    db --- v1
    redis --- v2
    rabbitmq --- v3
    app1 --- v4
    app1 --- v5
    worker --- v4
    traefik --- v6
```

### 9.4 Healthchecks (todos os serviços, com `start_period`)

| Serviço | Healthcheck | start_period |
|---|---|---|
| `app` | HTTP GET `/health/` (python urllib) | 90s (migrations no 1º boot) |
| `db` | `pg_isready -U scsi -d scsi` | 30s |
| `redis` | `redis-cli ping` | 10s |
| `rabbitmq` | `rabbitmq-diagnostics check_port_connectivity` | 60s |
| `celery_worker` | `celery -A core inspect ping` | 60s |
| `celery_beat` | `tr "\0" " " < /proc/1/cmdline \| grep -q beat` | 60s |

O healthcheck do load balancer Traefik para o app envia `Host: portalcorretor.trade`, permitido por `ALLOWED_HOSTS`; sem esse hostname explícito, o Django pode responder `400 DisallowedHost` ao IP interno do container.

O Swarm **ignora `depends_on` em runtime**: a ordem de subida é garantida por healthchecks + `wait_for_db` nos entrypoints + `restart_policy` com delay (NFR-08).

### 9.5 Políticas de deploy (resilience + zero-downtime)

- Todos: `restart_policy: condition on-failure` com `delay: 10s`, `max_attempts: 5`, `window: 120s`.
- Todos: `resources` com `limits` e `reservations` de CPU/memória (tabela no Apêndice C; **2 vCores / 4 GB**).
- `app`: `update_config` com `order: start-first`, `failure_action: rollback`, `parallelism: 1`, `monitor: 60s` (NFR-07).

### 9.6 TLS wildcard (Traefik + Let's Encrypt + Cloudflare)

- Certificado **wildcard** cobrindo `portalcorretor.trade` e `*.portalcorretor.trade`.
- Challenge **DNS-01 obrigatório** com provider **Cloudflare** (TLS-01/HTTP-01 não cobrem wildcard). **Nunca** `tlschallenge` e `dnschallenge` simultâneos no mesmo resolver.
- Os domínios `main` e `sans` do certificado são definidos no router TLS do app; no Traefik, a configuração TLS do router substitui a configuração TLS do entrypoint.
- Token de API do Cloudflare com permissões **Zone > Zone > Read** e **Zone > DNS > Edit**, restrito à zona `portalcorretor.trade`, armazenado como Docker Secret versionado. A versão atual é `CLOUDFLARE_DNS_API_TOKEN_v2`, montada pelo Traefik no caminho estável `/run/secrets/CLOUDFLARE_DNS_API_TOKEN` (`CF_DNS_API_TOKEN_FILE`). O token **jamais** fica em texto claro no compose/stack ou em `.env` versionado.
- Traefik confia nas faixas de IP do Cloudflare (`forwardedHeaders.trustedIPs`) e redireciona http → https.

### 9.7 `docker-stack.yml` (referência de produção)

```yaml
networks:
  traefik_public:
    external: true
  scsi_v1_internal:
    name: scsi_v1_internal
    driver: overlay
    internal: true
  scsi_v1_egress:
    external: true

volumes:
  scsi_postgres_data: {}
  scsi_redis_data: {}
  scsi_rabbitmq_data: {}
  scsi_media: {}
  scsi_static: {}
  scsi_letsencrypt: {}

secrets:
  CLOUDFLARE_DNS_API_TOKEN_v2:
    external: true
  scsi_postgres_password:
    external: true
  scsi_rabbitmq_password:
    external: true
  scsi_secret_key:
    external: true
  scsi_email_host_password:
    external: true
  scsi_opencode_go_api_key:
    external: true

services:
  traefik:
    image: traefik:v3.8.2
    command:
      - --providers.swarm.endpoint=unix:///var/run/docker.sock
      - --providers.swarm.exposedbydefault=false
      - --providers.swarm.network=traefik_public
      - --entrypoints.web.address=:80
      - --entrypoints.websecure.address=:443
      - --entrypoints.web.http.redirections.entrypoint.to=websecure
      - --entrypoints.web.http.redirections.entrypoint.scheme=https
      - --entrypoints.web.forwardedHeaders.trustedIPs=173.245.48.0/20,103.21.244.0/22,103.22.200.0/22,103.31.4.0/22,141.101.64.0/18,108.162.192.0/18,190.93.240.0/20,188.114.96.0/20,197.234.240.0/22,198.41.128.0/17,162.158.0.0/15,104.16.0.0/13,104.24.0.0/14,172.64.0.0/13,131.0.72.0/22
      - --entrypoints.websecure.forwardedHeaders.trustedIPs=173.245.48.0/20,103.21.244.0/22,103.22.200.0/22,103.31.4.0/22,141.101.64.0/18,108.162.192.0/18,190.93.240.0/20,188.114.96.0/20,197.234.240.0/22,198.41.128.0/17,162.158.0.0/15,104.16.0.0/13,104.24.0.0/14,172.64.0.0/13,131.0.72.0/22
      - --entrypoints.websecure.http.tls=true
      - --certificatesresolvers.letsencrypt.acme.email=${LETSENCRYPT_EMAIL:?LETSENCRYPT_EMAIL_required}
      - --certificatesresolvers.letsencrypt.acme.storage=/letsencrypt/acme.json
      - --certificatesresolvers.letsencrypt.acme.dnschallenge.provider=cloudflare
      - --certificatesresolvers.letsencrypt.acme.dnschallenge.resolvers=1.1.1.1:53,8.8.8.8:53
      - --api.dashboard=false
      - --log.level=INFO
    environment:
      CF_DNS_API_TOKEN_FILE: /run/secrets/CLOUDFLARE_DNS_API_TOKEN
    secrets:
      - source: CLOUDFLARE_DNS_API_TOKEN_v2
        target: CLOUDFLARE_DNS_API_TOKEN
    networks:
      - traefik_public
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - scsi_letsencrypt:/letsencrypt
    ports:
      - target: 80
        published: 80
        mode: host
      - target: 443
        published: 443
        mode: host
    deploy:
      placement:
        constraints:
          - node.role == manager
      restart_policy:
        condition: on-failure
        delay: 10s
        max_attempts: 5
        window: 120s
      resources:
        limits:
          cpus: '0.30'
          memory: 256M
        reservations:
          cpus: '0.05'
          memory: 64M

  app:
    image: ghcr.io/enzoa7/scsi:latest
    env_file: .env
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/scsi_postgres_password
      RABBITMQ_PASSWORD_FILE: /run/secrets/scsi_rabbitmq_password
      SECRET_KEY_FILE: /run/secrets/scsi_secret_key
      EMAIL_HOST_PASSWORD_FILE: /run/secrets/scsi_email_host_password
      OPENCODE_GO_API_KEY_FILE: /run/secrets/scsi_opencode_go_api_key
    entrypoint: /app/docker/entrypoint.app.sh
    command: ['gunicorn', 'core.wsgi:application', '--bind', '0.0.0.0:8000', '--workers', '3', '--timeout', '120']
    secrets:
      - scsi_postgres_password
      - scsi_rabbitmq_password
      - scsi_secret_key
      - scsi_email_host_password
      - scsi_opencode_go_api_key
    networks:
      - traefik_public
      - scsi_v1_internal
    volumes:
      - scsi_media:/app/media
      - scsi_static:/app/staticfiles
    healthcheck:
      test:
        - CMD-SHELL
        - python -c 'import urllib.request; assert urllib.request.urlopen("http://localhost:8000/health/", timeout=3).status == 200'
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 90s
    deploy:
      replicas: 2
      update_config:
        parallelism: 1
        order: start-first
        failure_action: rollback
        delay: 15s
        monitor: 60s
      restart_policy:
        condition: on-failure
        delay: 10s
        max_attempts: 5
        window: 120s
      resources:
        limits:
          cpus: '0.60'
          memory: 448M
        reservations:
          cpus: '0.15'
          memory: 128M
      labels:
        - traefik.enable=true
        - 'traefik.http.routers.app.rule=Host(`portalcorretor.trade`) || HostRegexp(`^[a-z0-9-]+\.portalcorretor\.trade$$`)'
        - traefik.http.routers.app.entrypoints=websecure
        - traefik.http.routers.app.tls.certresolver=letsencrypt
        - traefik.http.routers.app.tls.domains[0].main=portalcorretor.trade
        - traefik.http.routers.app.tls.domains[0].sans=*.portalcorretor.trade
        - traefik.http.services.app.loadbalancer.server.port=8000
        - traefik.http.services.app.loadbalancer.healthcheck.path=/health/
        - traefik.http.services.app.loadbalancer.healthcheck.interval=30s
        - traefik.http.services.app.loadbalancer.healthcheck.hostname=portalcorretor.trade
        - traefik.swarm.network=traefik_public

  db:
    image: postgres:18
    environment:
      POSTGRES_DB: scsi
      POSTGRES_USER: scsi
      POSTGRES_PASSWORD_FILE: /run/secrets/scsi_postgres_password
    secrets:
      - scsi_postgres_password
    networks:
      - scsi_v1_internal
    volumes:
      - scsi_postgres_data:/var/lib/postgresql
    healthcheck:
      test: ['CMD-SHELL', 'pg_isready -U scsi -d scsi']
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 30s
    deploy:
      restart_policy:
        condition: on-failure
        delay: 10s
        max_attempts: 5
        window: 120s
      resources:
        limits:
          cpus: '0.75'
          memory: 1G
        reservations:
          cpus: '0.30'
          memory: 512M

  redis:
    image: redis:8-alpine
    command: ['redis-server', '--appendonly', 'yes']
    networks:
      - scsi_v1_internal
    volumes:
      - scsi_redis_data:/data
    healthcheck:
      test: ['CMD', 'redis-cli', 'ping']
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 10s
    deploy:
      restart_policy:
        condition: on-failure
        delay: 10s
        max_attempts: 5
        window: 120s
      resources:
        limits:
          cpus: '0.25'
          memory: 192M
        reservations:
          cpus: '0.05'
          memory: 48M

  rabbitmq:
    image: ghcr.io/enzoa7/scsi-rabbitmq:latest
    hostname: rabbitmq
    environment:
      RABBITMQ_DEFAULT_USER: scsi
      RABBITMQ_DEFAULT_VHOST: scsi
    secrets:
      - scsi_rabbitmq_password
    networks:
      - scsi_v1_internal
    volumes:
      - scsi_rabbitmq_data:/var/lib/rabbitmq
    healthcheck:
      test: ['CMD', 'rabbitmq-diagnostics', 'check_port_connectivity']
      interval: 30s
      timeout: 10s
      retries: 5
      start_period: 60s
    deploy:
      restart_policy:
        condition: on-failure
        delay: 10s
        max_attempts: 5
        window: 120s
      resources:
        limits:
          cpus: '0.50'
          memory: 448M
        reservations:
          cpus: '0.20'
          memory: 192M

  celery_worker:
    image: ghcr.io/enzoa7/scsi:latest
    env_file: .env
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/scsi_postgres_password
      RABBITMQ_PASSWORD_FILE: /run/secrets/scsi_rabbitmq_password
      SECRET_KEY_FILE: /run/secrets/scsi_secret_key
      EMAIL_HOST_PASSWORD_FILE: /run/secrets/scsi_email_host_password
      OPENCODE_GO_API_KEY_FILE: /run/secrets/scsi_opencode_go_api_key
    entrypoint: /app/docker/entrypoint.celery.sh
    command: ['celery', '-A', 'core', 'worker', '-l', 'info', '--concurrency', '2']
    secrets:
      - scsi_postgres_password
      - scsi_rabbitmq_password
      - scsi_secret_key
      - scsi_email_host_password
      - scsi_opencode_go_api_key
    networks:
      - scsi_v1_internal
      - scsi_v1_egress
    volumes:
      - scsi_media:/app/media
    healthcheck:
      test:
        - CMD-SHELL
        - celery -A core inspect ping | grep -q pong
      interval: 60s
      timeout: 15s
      retries: 3
      start_period: 60s
    deploy:
      replicas: 1
      restart_policy:
        condition: on-failure
        delay: 10s
        max_attempts: 5
        window: 120s
      resources:
        limits:
          cpus: '0.80'
          memory: 704M
        reservations:
          cpus: '0.20'
          memory: 192M

  celery_beat:
    image: ghcr.io/enzoa7/scsi:latest
    env_file: .env
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/scsi_postgres_password
      RABBITMQ_PASSWORD_FILE: /run/secrets/scsi_rabbitmq_password
      SECRET_KEY_FILE: /run/secrets/scsi_secret_key
      EMAIL_HOST_PASSWORD_FILE: /run/secrets/scsi_email_host_password
      OPENCODE_GO_API_KEY_FILE: /run/secrets/scsi_opencode_go_api_key
    entrypoint: /app/docker/entrypoint.celery.sh
    command: ['celery', '-A', 'core', 'beat', '-l', 'info', '-s', '/tmp/celerybeat-schedule']
    secrets:
      - scsi_postgres_password
      - scsi_rabbitmq_password
      - scsi_secret_key
      - scsi_email_host_password
      - scsi_opencode_go_api_key
    networks:
      - scsi_v1_internal
      - scsi_v1_egress
    healthcheck:
      test:
        - CMD-SHELL
        - tr '\0' ' ' < /proc/1/cmdline | grep -q beat
      interval: 60s
      timeout: 10s
      retries: 3
      start_period: 60s
    deploy:
      replicas: 1
      restart_policy:
        condition: on-failure
        delay: 10s
        max_attempts: 5
        window: 120s
      resources:
        limits:
          cpus: '0.25'
          memory: 128M
        reservations:
          cpus: '0.05'
          memory: 48M
```

### 9.8 `Dockerfile` e entrypoints (referência)

```dockerfile
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN chmod +x docker/*.sh

EXPOSE 8000

ENTRYPOINT ['/app/docker/entrypoint.app.sh']
CMD ['gunicorn', 'core.wsgi:application', '--bind', '0.0.0.0:8000', '--workers', '3', '--timeout', '120']
```

```dockerfile
# docker/rabbitmq/Dockerfile — imagem própria do broker
# (a imagem oficial não suporta RABBITMQ_DEFAULT_PASS_FILE desde o 3.9; a senha chega via wrapper)
FROM rabbitmq:4.1-management

COPY docker/entrypoint.rabbitmq.sh /usr/local/bin/entrypoint-scsi.sh
RUN chmod +x /usr/local/bin/entrypoint-scsi.sh

ENTRYPOINT ['entrypoint-scsi.sh']
CMD ['rabbitmq-server']
```

```bash
#!/bin/sh
# docker/entrypoint.rabbitmq.sh — lê o secret e exporta a senha antes do entrypoint original
set -e

export RABBITMQ_DEFAULT_PASS="$(cat /run/secrets/scsi_rabbitmq_password)"

exec docker-entrypoint.sh "$@"
```

Build da imagem do broker (contexto na raiz do repositório): `docker build -f docker/rabbitmq/Dockerfile -t ghcr.io/enzoa7/scsi-rabbitmq:latest .`

> Antes de fixar o Dockerfile, valide na imagem base que o entrypoint original está no PATH: `docker run --rm rabbitmq:4.1-management command -v docker-entrypoint.sh`.

```bash
#!/bin/sh
# docker/entrypoint.app.sh — app: espera DB, migra (advisory lock), coleta statics com --clear
# Segredos sao lidos pelo settings.py via *_FILE (Docker Secrets) — nada de senhas aqui.
set -e

python manage.py wait_for_db
python manage.py migrate_safely
python manage.py collectstatic --clear --noinput

exec "$@"
```

```bash
#!/bin/sh
# docker/entrypoint.celery.sh — celery: SOMENTE espera o DB. NAO roda migrations nem collectstatic.
set -e

python manage.py wait_for_db

exec "$@"
```

### 9.9 Ambiente local (Docker Compose)

`docker-compose.yml` para desenvolvimento com os mesmos serviços (`app`, `db`, `redis`, `rabbitmq`, `celery_worker`, `celery_beat`, `traefik` — este último em modo simples, HTTP na porta 80, sem TLS), `DEBUG=True`, `ALLOWED_HOSTS=localhost,127.0.0.1`, `EMAIL_BACKEND` de console e `.env` de desenvolvimento (separado do de produção). **No ambiente local não há Docker Secrets:** as credenciais ficam como variáveis diretas no `.env` de dev (`POSTGRES_PASSWORD`, `RABBITMQ_PASSWORD`, `SECRET_KEY` de dev) e o `read_secret` do `settings.py` usa o fallback de variável. O serviço `rabbitmq` local define `RABBITMQ_DEFAULT_USER=scsi`, `RABBITMQ_DEFAULT_PASS=scsi` e `RABBITMQ_DEFAULT_VHOST=scsi` (mesmo vhost da produção). Entrypoints idênticos aos de produção (`wait_for_db`, migrations com advisory lock, `collectstatic --clear`).

```bash
docker compose up --build
```

### 9.10 Scripts de operação

**`scripts/deploy.sh`** — executado na própria VPS; ciclo completo [P0]:

1. Carrega o `.env` com **parser seguro de KEY=VALUE** (**jamais** `source`/`.` — caracteres especiais `& $ * @` quebram o shell);
2. Valida pré-condições: Swarm ativo (a saída de `docker info` contém `Swarm: active`); **os 6 Docker Secrets existentes** via `docker secret inspect` (`CLOUDFLARE_DNS_API_TOKEN_v2`, `scsi_postgres_password`, `scsi_rabbitmq_password`, `scsi_secret_key`, `scsi_email_host_password`, `scsi_opencode_go_api_key`); redes overlay `traefik_public` e `scsi_v1_egress` existentes; `DEBUG=False`; `localhost` presente em `ALLOWED_HOSTS`;
3. `git pull`;
4. Build e push das duas imagens para o GHCR (`ghcr.io/enzoa7/scsi` e `ghcr.io/enzoa7/scsi-rabbitmq`, esta com `docker build -f docker/rabbitmq/Dockerfile`);
5. `docker stack deploy -c docker-stack.yml scsi --with-registry-auth`;
6. Força o rollout de `app`, `celery_worker` e `celery_beat` (`docker service update --force`);
7. Modo `--skip-build`: redeploy de configuração sem rebuild.

**`scripts/backup.sh`** [P0]: `pg_dump` do PostgreSQL (via `docker exec` no serviço `db`) + backup do volume de media (via contenedor efêmero com o volume montado), gravados em diretório de backups, com **rotação por tempo** (ex.: exclusão de backups com mais de N dias via `find -mtime`).

---

## 10. Guia de deploy em VPS Ubuntu 26.04 (do zero)

> Objetivo: VPS Ubuntu 26.04 → stack SCSI completo em Docker Swarm com TLS wildcard via DNS-01 (Cloudflare). Substitua `<IP_PUBLICO_VPS>` pelo IP público da VPS e os valores entre `<>` pelos seus.

### Passo 1 — Acesso e atualização do sistema

```bash
ssh root@51.161.102.133
apt update && apt upgrade -y
timedatectl set-timezone America/Sao_Paulo
```

### Passo 2 — Instalação do Docker (método oficial)

```bash
curl -fsSL https://get.docker.com | sh
docker --version
docker info
```

(Opcional, para usar o Docker sem root:)

```bash
usermod -aG docker <SEU_USUARIO>
# efetue logout/login ou: newgrp docker
```

### Passo 3 — Inicialização do Docker Swarm

```bash
docker swarm init --advertise-addr 51.161.102.133
docker node ls
```

### Passo 4 — Criação das redes overlay (ANTES do deploy)

```bash
docker network create -d overlay --attachable traefik_public
docker network create -d overlay scsi_v1_egress
docker network ls
```

> A rede `scsi_v1_internal` é **declarada no próprio `docker-stack.yml`** (`internal: true`) e será criada pelo deploy.

### Passo 5 — Token de API do Cloudflare (escopo DNS na zona portalcorretor.trade)

1. Acesse o dashboard Cloudflare → **My Profile → API Tokens → Create Token → Custom token**;
2. **Permissions:** `Zone → DNS → Edit`;
3. **Zone Resources:** `Include → Specific zone → portalcorretor.trade`;
4. Continue → resumo → **Create Token** → copie o token (exibido uma única vez).

### Passo 6 — Criação dos Docker Secrets

```bash
read -r -s -p 'Token Cloudflare: ' CLOUDFLARE_TOKEN
printf '\n'
printf '%s' "$CLOUDFLARE_TOKEN" | docker secret create CLOUDFLARE_DNS_API_TOKEN_v2 -
unset CLOUDFLARE_TOKEN
docker secret ls
```

Demais secrets de produção:

```bash
# Senhas de banco e broker — hex (sem caracteres que quebram URLs)
openssl rand -hex 24 | docker secret create scsi_postgres_password -
openssl rand -hex 24 | docker secret create scsi_rabbitmq_password -

# SECRET_KEY do Django
openssl rand -hex 50 | docker secret create scsi_secret_key -

# Segredos fornecidos por você (digite em silêncio — o valor não fica no histórico do shell)
read -s SMTP_PASSWORD && printf '%s' "$SMTP_PASSWORD" | docker secret create scsi_email_host_password -
read -s OPENCODE_KEY && printf '%s' "$OPENCODE_KEY" | docker secret create scsi_opencode_go_api_key -
unset SMTP_PASSWORD OPENCODE_KEY

docker secret ls   # devem constar os 6: CLOUDFLARE_DNS_API_TOKEN_v2 + os 5 acima
```

> Nenhum segredo em texto claro no compose/stack ou em arquivos versionados (NFR-11).

### Passo 7 — DNS no Cloudflare (apontamento do domínio)

No dashboard Cloudflare, zona `portalcorretor.trade`, crie os registros:

- `A` · `portalcorretor.trade` · `51.161.102.133` · (proxy laranja opcional — os IPs do Cloudflare são confiáveis no Traefik);
- `A` · `*.portalcorretor.trade` · `51.161.102.133` · (opcional, se usar subdomínios).

```bash
dig +short portalcorretor.trade   # deve responder o IP/Cloudflare
```

### Passo 8 — Clone do projeto e .env de produção

```bash
cd /opt && git clone https://github.com/enzoa7/scsi.git && cd scsi
```

Crie o **`.env` de produção** (gitignored — separado do `.env` de desenvolvimento) **apenas com valores não sensíveis** — nenhuma senha ou chave neste arquivo (todos os segredos são Docker Secrets do Passo 6) — com o **padrão exato**:

```bash
cat > .env <<'EOF'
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
EMAIL_HOST=<SMTP_HOST>
EMAIL_PORT=587
EMAIL_HOST_USER=<SMTP_USER>
EMAIL_USE_TLS=True
DEFAULT_FROM_EMAIL=contato@portalcorretor.trade
OPENCODE_GO_BASE_URL=https://opencode.ai/inference/go/openai/v1
AI_MODEL_NAME=mimo-v2.6-flash
LETSENCRYPT_EMAIL=contato@portalcorretor.trade
EOF
chmod 600 .env
```

> `ALLOWED_HOSTS` recebe **apenas hostnames** (o `.` inicial cobre qualquer subdomínio; `localhost`/`127.0.0.1` são obrigatórios para o healthcheck interno do container). `CSRF_TRUSTED_ORIGINS` recebe **sempre a URL com esquema https** com wildcard de subdomínio.

### Passo 9 — Login no GHCR (registry da imagem)

```bash
echo '<GITHUB_PAT_COM_WRITE_PACKAGES>' | docker login ghcr.io -u enzoa7 --password-stdin
```

### Passo 10 — Deploy do stack (com healthchecks e restart policies)

**Via script (recomendado — build, push e deploy completos das duas imagens, app e broker):**

```bash
chmod +x scripts/*.sh
./scripts/deploy.sh
```

**Ou manualmente (imagem já publicada no GHCR):**

```bash
docker stack deploy -c docker-stack.yml scsi --with-registry-auth
```

### Passo 11 — Verificação dos serviços

```bash
docker stack services scsi
docker service ps scsi_app --no-trunc
docker service ps scsi_celery_worker
docker stack ps scsi
curl -I http://localhost/health/ -H 'Host: portalcorretor.trade'   # interno, sem sair da VPS
```

Verificação dos segredos e da conectividade:

```bash
docker secret ls                                                 # os 6 secrets presentes
docker service logs scsi_db --tail 50                            # sem 'password authentication failed'
docker exec $(docker ps -q -f name=scsi_rabbitmq) rabbitmqctl list_vhosts   # deve listar o vhost 'scsi'
docker service inspect scsi_app --format '{{json .Spec.TaskTemplate.ContainerSpec.Env}}'   # sem senhas ou chaves
```

### Passo 12 — Verificação da emissão do certificado wildcard (DNS-01)

```bash
docker service logs scsi_traefik --tail 100 | grep -iE 'acme|letsencrypt|certificate'
# aguarde registros do tipo: "Register... Generating certificate for domain portalcorretor.trade..."
openssl s_client -servername portalcorretor.trade -connect portalcorretor.trade:443 2>/dev/null \
  | openssl x509 -noout -subject -ext subjectAltName
# confira: DNS:portalcorretor.trade, DNS:*.portalcorretor.trade
curl -I https://portalcorretor.trade/health/
```

> O challenge **DNS-01** é obrigatório para wildcard (TLS-01/HTTP-01 não cobrem wildcard). O Traefik lê o token pelo arquivo do secret (`CF_DNS_API_TOKEN_FILE=/run/secrets/CLOUDFLARE_DNS_API_TOKEN`) — o challenge é resolvido pela API do Cloudflare usando o token criado no Passo 5.

### Passo 13 — Redeploys e operação contínua

```bash
./scripts/deploy.sh              # ciclo completo: git pull + build + push + deploy + rollout
./scripts/deploy.sh --skip-build # redeploy de configuração sem rebuild
docker service update --force scsi_app           # forçar rollout apenas do app
docker service rollback scsi_app                # rollback manual, se necessário
```

**Smoke test pós-deploy:** criar conta de corretora → login → recuperação de senha por email (valida o secret SMTP) → cadastrar ramos/seguradoras/cliente → proposta com itens cobertos → **Gerar apólice** → sinistro sobre item coberto → negócio no kanban → **Resumir com IA** → notificação → chat com streaming → relatório em PDF/CSV.

---

## 11. Integração de IA

### 11.1 Modelo e LLM

- Agentes construídos com **LangChain > 1.0** e **LangGraph**; LLM **exclusivamente MiMo-V2.6-Flash via OpenCode Go** (client compatível OpenAI apontado para `https://opencode.ai/inference/go/openai/v1`; ID do modelo `mimo-v2.6-flash`; chave via Docker Secret `scsi_opencode_go_api_key`, lida por `OPENCODE_GO_API_KEY_FILE`).
- Toda chamada ao Go identifica o cliente como `SCSI/1.0` e envia `x-opencode-session` estável: a mesma sessão salva do chat reutiliza o mesmo identificador; cada tarefa de resumo usa um identificador derivado do ID da task Celery, preservado em retries.
- Todo processamento pesado roda **no Celery** (worker com egress para a API); o app web **jamais** chama a API do LLM diretamente (NFR: nunca bloqueante + topologia de redes — só `celery_worker`/`celery_beat` têm saída à internet).

### 11.2 Tools (sempre tenant-scoped)

Tools LangChain com acesso a dados **sempre filtrados pela corretora do usuário** (`brokerage_id` capturado no contexto da task): busca de clientes, apólices, propostas, sinistros, endossos, renovações, negócios, comissões, anexos (metadados) e agregações (contagem/sumário por período). Cada tool retorna dados serializados do ORM — somente leitura.

### 11.3 Agente "Resumir com IA" (FR-22)

- LangGraph `StateGraph`: tools de coleta → síntese → **resumo com insights** (relacionamentos, riscos, histórico, valores) em PT-BR.
- Celery task `ai.tasks.generate_entity_summary(entity_type, entity_id)`: monta o agente com o tenant, busca **todos os registros relacionados** à entidade, gera o resumo e **salva em `ai_summary`**; ao final, cria `Notification` para o usuário solicitante (FR-24).
- Disparo pela UI: botão **"Resumir com IA"** na tela de detalhes (cliente, proposta, apólice, sinistro, negociação) → loading no botão + toast "sua análise está sendo processada e você será notificado ao concluir" (seção 13).

### 11.4 Agente de chat (FR-23)

- Tela no **menu lateral**; **sessões de chat salvas por usuário** (`ChatSession`/`ChatMessage`).
- Agente LangGraph (ReAct) com as tools da seção 11.2, respondendo **com base nos dados da corretora do usuário**.
- **Streaming:** o worker publica os chunks da resposta em canal Redis (`chat:<message_id>`); a view SSE do app assina o canal e retransmite ao browser (o app não precisa de egress — apenas Redis interno); ao concluir, a mensagem `assistant` é persistida com o conteúdo completo.
- **Markdown:** a resposta da IA é em Markdown; o template renderiza Markdown → HTML por templatetag sanitizada (`markdown` + `bleach`, whitelist) — sem HTML cru da IA.

### 11.5 Beat (agendados)

- Tarefas agendadas [P1]: lembretes de renovação/vencimento (criam notificações), limpeza de sessões expiradas.

### 11.6 Renderização de Markdown (templatetag)

```python
# base/templatetags/markdown_tags.py (trecho)
import bleach
import markdown
from django import template
from django.utils.safestring import mark_safe

register = template.Library()

ALLOWED_TAGS = ['p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'h1', 'h2', 'h3', 'blockquote', 'code', 'pre', 'table', 'thead', 'tbody', 'tr', 'th', 'td']

@register.filter
def to_html(value):
    html = markdown.markdown(value, extensions=['tables', 'fenced_code'])
    return mark_safe(bleach.clean(html, tags=ALLOWED_TAGS, attributes={}))
```

Uso: `{{ message.content|to_html }}`.

---

## 12. Design system e UI/UX

### 12.1 Arquivo de referência [P0]

- Referência canônica: `design_system/design-system.html` — shell Duralux, componentes e padrões Bootstrap, com alternância light/dark.
- O HTML referencia recursos locais em `design_system/refs/duralux/` (CSS, JavaScript, ícones e imagens). Esses recursos ou equivalentes locais precisam estar disponíveis para renderizar a referência completa.

**Todo** o design do sistema — cores semânticas, componentes, tipografia, navegação e shell — **respeita rigorosamente** `design_system/design-system.html`. Os temas claro e escuro seguem o controle de tema demonstrado na referência.

### 12.2 Regras de UI [P0/P1]

- Botão de **alternância light/dark** com preferência persistida por usuário (localStorage + perfil).
- **Responsividade** em todos os tamanhos de tela (NFR-01), com jornadas fluidas (menus, breadcrumbs, atalhos por persona) e **contraste** adequado fonte/fundo (AA/WCAG) nos dois modos.
- Componentes padronizados pelo design system: botões, inputs, tabelas, cards, badges de status (cores/estados do pipeline e de propostas/apólices/sinistros), modais, toasts, tabs, empty states, skeletons de loading.
- Interface 100% em **português brasileiro**; código em inglês; datas/valores localizados (pt-BR, `America/Sao_Paulo`).

---

## 13. Notificações e UX assíncrona

### 13.1 Modelo

- `base.Notification`: por usuário (`title`, `message`, `url` de destino, `read_at`); listagem "não lidas" no sino do topo + página "todas"; marcar como lida individualmente e em massa.

### 13.2 Padrão obrigatório de UX para tarefas em background (NFR-04)

1. Usuário dispara a ação (ex.: **"Resumir com IA"**);
2. O botão entra em **loading** imediatamente (spinner, estado desabilitado);
3. Toast/aviso: "Sua análise está sendo processada em segundo plano — você será notificado ao concluir";
4. A request retorna **instantaneamente** (a tarefa roda no Celery) — **nenhum bloqueio** de tela;
5. Ao concluir, a task cria a `Notification` (com link para a entidade atualizada) e a UI exibe a notificação (badge + toast em tempo near-real-time via polling leve ou SSE de notificações).

### 13.3 Integrações

- Resumos de IA (cliente/proposta/apólice/sinistro/negócio) → notificação com link para a entidade (o `ai_summary` atualizado aparece na tela de detalhes);
- Lembretes agendados (beat): renovações/vencimentos → notificações [P1].

---

## 14. Relatórios e dashboard

### 14.1 Relatórios (FR-16) — menu e tela dedicados

Todos com filtros (período, seguradora, ramo, agente, produtor, status) e **exportação PDF e CSV**:

| Relatório | Conteúdo |
|---|---|
| Carteira de clientes | Clientes ativos, novos por período, por ramo/produtor |
| Produção (propostas/apólices) | Volumes, taxas de conversão, prêmios por período |
| Prêmios por seguradora/ramo | Distribuição e evolução |
| Comissões e repasses | Corretora × agentes × produtores; pendentes vs. pagas; realização por período |
| Sinistros | Por status, ramo, seguradora e período; valores estimados/aprovados |
| Renovações e vencimentos | Apólices a vencer, renovações realizadas/perdidas |
| Funil de negociações | Deals por etapa, conversão entre etapas |

- **CSV:** nativo (`csv.writer` + `HttpResponse` com content-type e BOM UTF-8 para Excel).
- **PDF:** **ReportLab** (platypus — tabelas, cabeçalhos, rodapés, filtros aplicados); **PyPDF** para operações de PDF (união/extração de páginas em exports compostos).

### 14.2 Dashboard (FR-17)

- **KPIs:** clientes ativos, apólices ativas, prêmio total em vigor, comissões (recebidas/pendentes), sinistros abertos, negócios em aberto.
- **Gráficos** (Chart.js ou equivalente aderente ao design system):
  - **Funil de negociações/leads em forma de funil com níveis** (uma barra por etapa do pipeline com contagem e taxa de conversão — cores das etapas do CRM) [P0];
  - Prêmios/comissões por mês (linha/área);
  - Apólices por ramo (donut);
  - Sinistros por status (barras);
  - Top seguradoras e produtividade por agente/produtor (barras horizontais).
- **Insights:** destaque automático de: carteira concentrada em poucos clientes/seguradoras, apólices a vencer em 30 dias, sinistros parados em análise, deals sem movimentação.
- Todos os números escopados ao tenant e ao papel do usuário (matriz 8.3).

---

## 15. Sprints de implementação

> Formato checklist: marque com **X** dentro de `[ ]` quando a tarefa for concluída. Ordem lógica: fundação → infra local → autenticação/tenant → UI base → catálogos/clientes → propostas/apólices → sinistros/endossos/renovações → parceiros/comissões → CRM → anexos → relatórios/dashboard → notificações → IA → docs/dados fake/backup → produção.

### Sprint 1 — Fundação do projeto

- [X] Criar repositório Git com `.gitignore` (ignorar `.venv/`, `.env`, `media/`, `staticfiles/`)
- [X] Instalar Python > 3.13 e criar ambiente virtual `.venv` na raiz do projeto
- [X] Instalar Django > 6.0 e criar o projeto com apps na raiz (projeto `core`)
- [X] Criar o app `base` (recursos compartilhados) na raiz
- [X] Criar `requirements.txt` na raiz com dependências (Django, django-environ, psycopg, whitenoise, celery, redis, langchain, langgraph, markdown, bleach, reportlab, pypdf, dj-celery-panel, pillow)
- [X] Criar `.env` e `.env.example` na raiz com valores não sensíveis (DEBUG, ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, POSTGRES_*/RABBITMQ_* de dev, SECRET_KEY de dev)
- [X] Configurar `core/settings.py` (único) com django-environ + helper `read_secret` (`*_FILE` → Docker Secrets; fallback de variável em dev): SECRET_KEY, ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, DATABASES por partes, CELERY_BROKER_URL montada com escape, CACHES, TIME_ZONE='America/Sao_Paulo', LANGUAGE_CODE='pt-br', USE_TZ
- [X] Configurar STORAGES com WhiteNoise (`CompressedStaticFilesStorage`), STATIC_ROOT e MEDIA_ROOT
- [X] Criar `base.HealthView` (200, sem banco, sem auth) e rota `/health/` em `core/urls.py`
- [X] Configurar `SECURE_REDIRECT_EXEMPT = [r'^health/$']` para o healthcheck
- [X] Primeiro commit com estrutura validada (`python manage.py check`)

### Sprint 2 — Infra local (Docker Compose) e Celery

- [X] Escrever `Dockerfile` (python:3.13-slim, requirements, código, entrypoints)
- [X] Criar a imagem própria do RabbitMQ: `docker/rabbitmq/Dockerfile` (base `rabbitmq:4.1-management`) + `docker/entrypoint.rabbitmq.sh` (lê o secret `scsi_rabbitmq_password` e exporta `RABBITMQ_DEFAULT_PASS` antes do entrypoint original)
- [X] Criar management command `wait_for_db` (aguarda PostgreSQL com deadline)
- [X] Criar management command `migrate_safely` (migrations com advisory lock `pg_advisory_lock`)
- [X] Escrever `docker/entrypoint.app.sh` (`wait_for_db` → `migrate_safely` → `collectstatic --clear --noinput` → `exec "$@"` — sem manipulação de segredos, lidos pelo settings)
- [X] Escrever `docker/entrypoint.celery.sh` (apenas `wait_for_db` → `exec "$@"` — sem migrations, sem collectstatic, sem segredos)
- [X] Integrar Celery ao Django (`core/celery.py`, `core/__init__.py`, CELERY_BROKER_URL RabbitMQ, CELERY_RESULT_BACKEND Redis)
- [X] Escrever `docker-compose.yml` local com serviços: app, db (postgres), redis, rabbitmq (`RABBITMQ_DEFAULT_VHOST=scsi`), celery_worker, celery_beat, traefik (HTTP simples :80)
- [X] Instalar e registrar `dj-celery-panel` no admin do Django
- [X] Subir o ambiente local (`docker compose up --build`) e validar `/health/`, admin e uma task de exemplo no painel

### Sprint 3 — Autenticação, tenant e onboarding

- [X] Criar app `accounts` com `Brokerage` (razão social e CNPJ obrigatórios, CNPJ único) e `User` custom (email como USERNAME_FIELD)
- [X] Definir `AUTH_USER_MODEL` e papéis (`owner`, `agent`, `producer`) com permissões por grupo
- [X] Criar models abstratas em `base` (timestamps `created_at`/`updated_at` + FK tenant `brokerage`)
- [X] Implementar `TenantMiddleware` (`request.tenant` a partir do usuário logado)
- [X] Implementar `TenantQuerySet`/`TenantManager` com `for_user()` (filtro automático por corretora)
- [X] Implementar login por email (auth nativa do Django) com templates PT-BR conforme o design system
- [X] Implementar recuperação de senha nativa do Django com disparo de email (SMTP do `.env`)
- [X] Implementar tela de criar conta: registro do usuário + dados da corretora (CNPJ e Razão Social obrigatórios) em transação (tenant + `owner`)
- [X] Implementar landing page pública na raiz (`/`) com apresentação e CTAs para login/criar conta
- [X] Restringir todas as views autenticadas (rotas fechadas; exceto landing/login/signup/health)

### Sprint 4 — Layout base e design system

- [X] Versionar `design-system.html` e os recursos locais que ele referencia (ou fornecer equivalentes locais para os recursos ausentes)
- [X] Criar layout base autenticado (sidebar + topbar + área de conteúdo) conforme o design system
- [X] Implementar botão de alternância light/dark com persistência por usuário
- [X] Criar componentes reutilizáveis no padrão do design system (botões, tabelas, cards, badges, modais, toasts, skeletons)
- [X] Garantir responsividade em todos os breakpoints (mobile-first)
- [X] Implementar menu lateral por papel de usuário + item de acesso ao chat de IA
- [X] Criar redirecionamento pós-login para o dashboard

### Sprint 5 — Catálogos e clientes

- [X] Criar app `insurers` com models `InsuranceCompany` e `Branch` (tenant FK, created_at/updated_at)
- [X] Implementar CRUDs CBV de seguradoras com busca e filtros
- [X] Implementar CRUDs CBV de ramos com busca e ativação/inativação
- [X] Criar app `clients` com model `Client` (tipos, documentos, contato, endereço, `ai_summary` blank)
- [X] Implementar CRUD de clientes com busca/filtros e tela de detalhes
- [X] Registrar todos os models no admin com `TenantModelAdmin` (escopo do tenant + `list_filter`)

### Sprint 6 — Propostas, itens cobertos e apólices

- [X] Criar app `coverages` com `CoveredItem` (FKs opcionais proposal/policy + CheckConstraint "exatamente um") e `Coverage`
- [X] Criar app `proposals` com `Proposal` (status, prêmio, alíquota de comissão, vínculos, `ai_summary`)
- [X] Implementar CRUD de propostas com formsets de itens cobertos (tipos, atributos JSON, valor segurado) e coberturas
- [X] Criar app `policies` com `Policy` (número único por corretora, status, vigência, `ai_summary`)
- [X] Implementar botão **"Gerar apólice"** na proposta: copia dados + itens cobertos + coberturas, marca `converted`, registra comissão e redireciona à apólice
- [X] Implementar CRUD de apólices com filtros (status, ramo, seguradora, período)
- [X] Registrar propostas/apólices/itens/coberturas no admin escopado ao tenant

### Sprint 7 — Sinistros, endossos e renovações

- [X] Criar app `claims` com `Claim` (FK `policy` + FK `covered_item` com validação de pertencimento ao item de apólice, status, valores, `ai_summary`)
- [X] Implementar CRUD de sinistros com fluxo de status e filtros
- [X] Criar app `endorsements` com `Endorsement` (sobre `Policy`: tipo, efetivação, `premium_delta`) e CRUD
- [X] Criar app `renewals` com `Renewal` (sobre `Policy`: datas, novo prêmio, status, `generated_policy` opcional) e CRUD
- [X] Implementar listagem de apólices próximas do vencimento (base das renovações)
- [X] Registrar sinistros/endossos/renovações no admin escopado ao tenant

### Sprint 8 — Parceiros e comissionamento

- [X] Criar app `partners` com `Agent` (pessoa ou empresa) e `Producer` (FK opcional para agente; 1 agente → N produtores)
- [X] Implementar CRUDs de agentes e produtores com vínculo opcional a usuários (OneToOne)
- [X] Criar app `commissions` com `Commission` (corretora, por apólice) e `CommissionSplit` (agente/produtor, percentual e valor, status, `paid_at`)
- [X] Calcular e registrar comissão + repasses no "Gerar apólice" (percentuais configurados em agente/produtor)
- [X] Implementar telas de comissões/repasses por nível (corretora, agentes, produtores) com filtros
- [X] Registrar parceiros e comissões no admin escopado ao tenant

### Sprint 9 — CRM (pipeline, kanban e grid)

- [X] Criar app `crm` com `Pipeline` (padrão por corretora), `PipelineStage` (nome, cor, ordem, flags won/lost) e `Deal` (posição, valor, `ai_summary`)
- [X] Criar pipeline padrão automaticamente no onboarding da corretora
- [X] Implementar CRUD de pipeline/etapas (nome, cor, ordem) para customização
- [X] Implementar visão **kanban** com colunas por etapa e **cards arrastáveis** (drag and drop → endpoint AJAX `DealMoveView` persistindo etapa e posição)
- [X] Implementar visão **grid** com filtros (responsável, etapa, período, valor)
- [X] Implementar conversão de negócio em proposta (deal → proposta) [P1]
- [X] Registrar CRM no admin escopado ao tenant

### Sprint 10 — Anexos e proteção de media

- [X] Criar `Attachment` em `base` com GenericForeignKey (clientes, propostas, apólices, sinistros) e storage privado
- [X] Implementar upload (vários formatos) com validação de tamanho/tipo nas quatro entidades
- [X] Implementar `AttachmentDownloadView` autenticada: verifica tenant + permissão sobre a entidade antes de servir o arquivo (FileResponse)
- [X] Garantir que nenhuma URL pública de media sirva arquivos (403/404 para acesso anônimo ou cross-tenant)
- [X] Exibir lista de anexos nas telas de detalhes das entidades

### Sprint 11 — Relatórios e dashboard

- [X] Criar app `reports` com menu e tela dedicados + filtros comuns (período, seguradora, ramo, agente, produtor, status)
- [X] Implementar exportação **CSV** (nativo, BOM UTF-8) para todos os relatórios
- [X] Implementar exportação **PDF** com **ReportLab** (tabelas, cabeçalho, filtros aplicados) e operações com **PyPDF**
- [X] Implementar relatórios: carteira, produção, prêmios por seguradora/ramo, comissões e repasses, sinistros, renovações/vencimentos, funil
- [X] Criar app `dashboard` com KPIs escopados ao tenant/papel
- [X] Implementar gráficos: evolução mensal (prêmios/comissões), apólices por ramo, sinistros por status, top seguradoras, produtividade por produtor/agente
- [X] Implementar **gráfico de funil de negociações/leads com níveis** (barra por etapa do pipeline, contagem e conversão, cores das etapas) [P0]
- [X] Implementar bloco de insights automáticos (concentrações, vencimentos em 30 dias, sinistros parados, deals sem movimentação)

### Sprint 12 — Notificações e UX assíncrona

- [X] Criar `Notification` em `base` (por usuário, título, mensagem, URL, `read_at`)
- [X] Implementar sino de notificações no topbar (contador de não lidas) + página "todas" + marcar como lida (individual e em massa)
- [X] Implementar padrão não-bloqueante: loading no botão + toast "você será notificado ao concluir" ao disparar tasks em background
- [X] Implementar atualização near-real-time do contador (polling leve ou SSE)

### Sprint 13 — IA (resumos, chat e streaming)

- [X] Criar app `ai` com `ChatSession` e `ChatMessage` (sessões por usuário; papel user/assistant; conteúdo Markdown)
- [X] Configurar o client LangChain para o LLM **MiMo-V2.6-Flash via OpenCode Go** (`OPENCODE_GO_BASE_URL`, `OPENCODE_GO_API_KEY`, `AI_MODEL_NAME`)
- [X] Implementar tools tenant-scoped (busca de clientes, apólices, propostas, sinistros, negócios, comissões; somente leitura, filtradas por `brokerage_id`)
- [X] Implementar o grafo LangGraph do agente de resumo (coleta → síntese com insights em PT-BR)
- [X] Implementar Celery task `generate_entity_summary` salvando o resumo em `ai_summary` e criando `Notification` ao final
- [X] Implementar botão **"Resumir com IA"** nas telas de detalhes de cliente, proposta, apólice, sinistro e negociação (loading + aviso + não bloqueante)
- [X] Implementar o grafo LangGraph do agente de chat (ReAct com tools) respondendo com base nos dados da corretora
- [X] Implementar streaming end-to-end: worker publica chunks em canal Redis → view SSE do app retransmite → chat exibe em tempo real
- [X] Persistir mensagem `assistant` completa ao final do stream (conteúdo em Markdown na sessão)
- [X] Implementar templatetag sanitizada de Markdown → HTML e usá-la no template do chat

### Sprint 14 — Documentação, dados fake e backup

- [X] Criar estrutura `docs/` com documentação de arquitetura, deploy, variáveis, design system e modelo de dados (com Mermaid)
- [X] Configurar MkDocs (Material + Mermaid) e publicar a documentação
- [X] Implementar management command `load_fake_data`: múltiplas corretoras, múltiplos cenários/use cases e **diversas datas diferentes** (histórico 24 meses: clientes, propostas, apólices, itens, sinistros, endossos, renovações, comissões, pipeline com deals em várias etapas, sessões de chat, notificações)
- [X] Escrever `scripts/backup.sh` (pg_dump + media) com rotação por tempo
- [X] Documentar rotina de restore a partir dos backups

### Sprint 15 — Deploy em produção (Docker Swarm na VPS)

- [X] Escrever `docker-stack.yml` completo: redes (`traefik_public` external, `scsi_v1_internal` internal, `scsi_v1_egress` external), associações exatas da seção 9.2, volumes nomeados, os 6 Docker Secrets (external), variáveis `*_FILE` no `environment` dos serviços e `env_file` apenas com valores não sensíveis
- [X] Configurar healthchecks de todos os serviços (app HTTP `/health/`, `pg_isready`, `redis-cli ping`, `rabbitmq-diagnostics check_port_connectivity`) com `start_period`
- [X] Configurar `restart_policy` (on-failure + delay/max_attempts/window) e `resources` (limits/reservations) em todos os serviços
- [X] Configurar `update_config` do app com `order: start-first` e `failure_action: rollback` (zero-downtime)
- [X] Configurar Traefik para o certificado wildcard via Let's Encrypt **DNS-01 + Cloudflare** lendo o secret (`CF_DNS_API_TOKEN_FILE=/run/secrets/CLOUDFLARE_DNS_API_TOKEN`), com `forwardedHeaders.trustedIPs` do Cloudflare e redirect http→https
- [ ] Construir/publicar as imagens no GHCR (`ghcr.io/enzoa7/scsi` e `ghcr.io/enzoa7/scsi-rabbitmq`) a partir do build local/CI
- [X] Escrever `scripts/deploy.sh` completo: parser seguro de .env, validações de pré-condições (Swarm ativo, os 6 Docker Secrets via `docker secret inspect`, redes traefik_public e scsi_v1_egress, DEBUG=False, localhost em ALLOWED_HOSTS), git pull, build e push das duas imagens, `docker stack deploy --with-registry-auth`, rollout forçado (app/celery_worker/celery_beat) e modo `--skip-build`
- [ ] Provisionar a VPS Ubuntu 26.04 seguindo a seção 10 (Docker, Swarm, redes, secrets, .env de produção)
- [ ] Executar o primeiro deploy (`./scripts/deploy.sh`) e verificar a emissão do certificado wildcard (DNS-01), todos os healthchecks e as verificações de secrets/vhost do Passo 11
- [ ] Executar o smoke test completo (seção 10, Passo 13) e validar dashboard/relatórios/IA em produção

---

## 16. Apêndice

### A. Variáveis de ambiente (`.env` — apenas valores não sensíveis)

| Variável | Desenvolvimento | Produção (padrão obrigatório) |
|---|---|---|
| `DEBUG` | `True` | `False` |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | `portalcorretor.trade,.portalcorretor.trade,localhost,127.0.0.1` |
| `CSRF_TRUSTED_ORIGINS` | `http://localhost` | `https://portalcorretor.trade,https://*.portalcorretor.trade` |
| `POSTGRES_HOST` / `POSTGRES_PORT` | `db` / `5432` | `db` / `5432` |
| `POSTGRES_DB` / `POSTGRES_USER` | `scsi` / `scsi` | `scsi` / `scsi` |
| `POSTGRES_PASSWORD` | `scsi` (texto claro — apenas dev) | **— via Docker Secret** (`POSTGRES_PASSWORD_FILE`) |
| `RABBITMQ_HOST` / `RABBITMQ_PORT` | `rabbitmq` / `5672` | `rabbitmq` / `5672` |
| `RABBITMQ_USER` / `RABBITMQ_VHOST` | `scsi` / `scsi` | `scsi` / `scsi` |
| `RABBITMQ_PASSWORD` | `scsi` (apenas dev) | **— via Docker Secret** (`RABBITMQ_PASSWORD_FILE`) |
| `SECRET_KEY` | valor de dev em texto claro | **— via Docker Secret** (`SECRET_KEY_FILE`) |
| `CELERY_RESULT_BACKEND` | `redis://redis:6379/0` | `redis://redis:6379/0` |
| `CACHE_URL` | `redis://redis:6379/1` | `redis://redis:6379/1` |
| `EMAIL_HOST` / `EMAIL_PORT` / `EMAIL_HOST_USER` / `EMAIL_USE_TLS` / `DEFAULT_FROM_EMAIL` | console backend em dev | SMTP real |
| `EMAIL_HOST_PASSWORD` | — (console em dev) | **— via Docker Secret** (`EMAIL_HOST_PASSWORD_FILE`) |
| `OPENCODE_GO_BASE_URL` | gateway OpenCode Go | gateway OpenCode Go |
| `OPENCODE_GO_API_KEY` | chave de dev | **— via Docker Secret** (`OPENCODE_GO_API_KEY_FILE`) |
| `AI_MODEL_NAME` | `mimo-v2.6-flash` | `mimo-v2.6-flash` |
| `LETSENCRYPT_EMAIL` | — | email do ACME |

Regras [P0]: `ALLOWED_HOSTS` = **apenas hostnames**, separados por vírgula (o `.` inicial cobre subdomínios; `localhost`/`127.0.0.1` obrigatórios pelo healthcheck interno). `CSRF_TRUSTED_ORIGINS` = **sempre com esquema https** e wildcard de subdomínio. Lidas via django-environ como listas separadas por vírgula. **Não existe** `DATABASE_URL` nem `CELERY_BROKER_URL`: o `settings.py` monta as conexões por partes e lê as senhas via `read_secret` (`*_FILE` → Docker Secrets em produção; variável direta apenas em dev).

### B. Docker Secrets (produção — todos os segredos, exclusivamente aqui)

| Secret | Uso |
|---|---|
| `CLOUDFLARE_DNS_API_TOKEN_v2` | Token Cloudflare (Zone > Zone > Read + Zone > DNS > Edit, zona `portalcorretor.trade`); montado pelo Traefik em `/run/secrets/CLOUDFLARE_DNS_API_TOKEN` e lido via `CF_DNS_API_TOKEN_FILE` |
| `scsi_postgres_password` | Senha do PostgreSQL: `POSTGRES_PASSWORD_FILE` no serviço `db` e `read_secret` no app/worker/beat |
| `scsi_rabbitmq_password` | Senha do RabbitMQ: wrapper da imagem própria (`RABBITMQ_DEFAULT_PASS`) e `RABBITMQ_PASSWORD_FILE` no app/worker/beat |
| `scsi_secret_key` | `SECRET_KEY` do Django (`SECRET_KEY_FILE`) |
| `scsi_email_host_password` | Senha SMTP (`EMAIL_HOST_PASSWORD_FILE`) |
| `scsi_opencode_go_api_key` | Chave da OpenCode Go (`OPENCODE_GO_API_KEY_FILE`) |

**Rotação (secrets são imutáveis):** 1) gere o novo valor; 2) crie o secret com um sufixo de versão novo (por exemplo, `_v3` quando `_v2` for a versão atual); 3) troque a senha no serviço em execução (Postgres: `ALTER USER scsi WITH PASSWORD '...'` — a variável da imagem só vale na primeira inicialização do volume; RabbitMQ: `rabbitmqctl change_password scsi ...`); 4) no `docker-stack.yml`, referencie o novo secret como `source` e mantenha `target: <nome-estável>` para o caminho `/run/secrets/<nome-estável>` não mudar; 5) atualize o pré-check em `scripts/deploy.sh` e execute `./scripts/deploy.sh --skip-build`.

### C. Resources sugeridos (VPS 2 vCores / 4 GB)

| Serviço | limits (cpus/mem) | reservations (cpus/mem) |
|---|---|---|
| traefik | 0.30 / 256M | 0.05 / 64M |
| app (×2) | 0.60 / 448M | 0.15 / 128M |
| db | 0.75 / 1G | 0.30 / 512M |
| redis | 0.25 / 192M | 0.05 / 48M |
| rabbitmq | 0.50 / 448M | 0.20 / 192M |
| celery_worker | 0.80 / 704M | 0.20 / 192M |
| celery_beat | 0.25 / 128M | 0.05 / 48M |

**Dimensionamento para 2 vCores / 4 GB:** soma dos `limits` ≈ 3,6 GB e das `reservations` ≈ 1,3 GB — folga para SO + Docker daemon (~0,5 GB). O PostgreSQL mantém a maior reserva (gargalo típico em VPS pequena) e o app preserva as **2 réplicas de 448M** para garantir o zero-downtime (`start-first`). Recomenda-se criar ~2 GB de swap na VPS como rede de segurança contra OOM em picos de processamento de IA.

### D. Management commands

| Command | Função |
|---|---|
| `wait_for_db` | Aguarda o PostgreSQL (usado em todos os entrypoints; ordem de subida sem `depends_on`) |
| `migrate_safely` | Migrations com advisory lock do PostgreSQL (uma réplica por vez) |
| `collectstatic --clear --noinput` | Coleta statics limpando STATIC_ROOT (builtin, com `--clear` obrigatório) |
| `load_fake_data` | Carga de dados fakes: múltiplos cenários e datas variadas |

### E. Decisões e premissas (protocolo de ambiguidade)

1. **`core` é o projeto Django** (settings/urls/wsgi/asgi + commands `wait_for_db`/`migrate_safely`) e **`base` concentra recursos compartilhados** (abstracts, middlewares, `Attachment`, `Notification`, `HealthView`, templatetags, landing).
2. **Custom user model** (`accounts.User`, email como `USERNAME_FIELD`) — ainda o sistema nativo de usuários/autenticação do Django (AbstractBaseUser + auth views nativas para login/recuperação).
3. **Nomes de rede normalizados** para `scsi_v1_internal`/`scsi_v1_egress` (redes externas criadas antes do deploy) e `scsi_v1_internal` declarada no stack com `internal: true`.
4. **Migrations com advisory lock** implementadas como command `migrate_safely` (envolve `migrate` com `pg_advisory_lock`).
5. **Streaming do chat via Redis pub/sub**: o worker (com egress) publica chunks; a view SSE do app (sem egress) retransmite ao browser — preserva a topologia de redes (app nunca acessa APIs externas).
6. **Anexos servidos por view autenticada** (não por rota pública de media); validação de tenant + permissão por entidade.
7. **Catálogos (seguradoras/ramos) escopados ao tenant** (cada corretora mantém o seu).
8. **Servidor de aplicação: gunicorn** em produção (runserver apenas em dev).
9. **Gráficos com Chart.js** (ou equivalente) aderentes ao design system; funil com níveis por etapa do pipeline.
10. **`is_staff` do tenant** = acesso ao Django admin escopado à corretora; superuser sem corretora = operação da plataforma.
11. **Imagens publicadas no GHCR:** `ghcr.io/enzoa7/scsi:latest` (app/worker/beat) e `ghcr.io/enzoa7/scsi-rabbitmq:latest` (broker próprio), com tags de versão por release.
12. **Beat single-replica** (replicas: 1) para evitar agendamentos duplicados.
13. **`deal → proposta` [P1]** e **lembretes de renovação via beat [P1]** — desejáveis, não bloqueiam o MVP.
14. **Produtor/agente podem existir sem usuário** (cadastro comercial sem login); vínculo OneToOne opcional.
15. **Cloudflare com proxy laranja opcional** — o Traefik confia nos IPs do Cloudflare (`forwardedHeaders.trustedIPs`) e o DNS-01 funciona em ambos os modos; manter a lista atualizada via cloudflare.com/ips.
16. **Postgres 18** com o volume montado em `/var/lib/postgresql` (PGDATA `/var/lib/postgresql/18/docker` — mudança de caminho da imagem 18+; dados persistem no volume nomeado).
17. **Todos os segredos de produção em Docker Secrets (6, Apêndice B)**: o `.env` de produção contém apenas valores não sensíveis; o `settings.py` lê os segredos via `read_secret` (`*_FILE`) e monta `DATABASES`/`CELERY_BROKER_URL` por partes — não existe `DATABASE_URL` nem `CELERY_BROKER_URL` com senha em arquivo.
18. **RabbitMQ com imagem própria** (`docker/rabbitmq/Dockerfile`): a imagem oficial não suporta `RABBITMQ_DEFAULT_PASS_FILE` desde o 3.9, então um wrapper lê o secret e exporta `RABBITMQ_DEFAULT_PASS` antes do entrypoint original; `RABBITMQ_DEFAULT_VHOST=scsi` cria o vhost usado pela `CELERY_BROKER_URL`.
19. **Desenvolvimento sem Docker Secrets:** o `.env` local define os valores diretos (`POSTGRES_PASSWORD`, `RABBITMQ_PASSWORD`, `SECRET_KEY` de dev) e o `read_secret` usa o fallback de variável.

### F. Comandos úteis de operação

```bash
docker stack services scsi                       # status dos serviços
docker service ps scsi_app                       # tarefas/réplicas do app
docker service logs scsi_traefik --tail 100 -f   # logs do Traefik (ACME/cert)
docker service update --force scsi_app           # forçar rollout do app
docker service rollback scsi_app                # rollback manual
docker secret ls                                 # secrets do Swarm
docker network ls                                # redes overlay
docker exec -it $(docker ps -q -f name=scsi_db) pg_dump -U scsi scsi > backup.sql
./scripts/deploy.sh --skip-build                 # redeploy sem rebuild
```

---

*Fim do documento — SCSI PRD v1.0 (2026-10-20).*
