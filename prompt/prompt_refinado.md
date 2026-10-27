<!-- PROMPT REFINADO — v2.0 -->
<!-- Estruturado com tags XML + linguagem mandatória (RFC 2119 adaptado ao PT-BR) -->
<!-- Otimizado para modelos de IA de última geração: estrutura inequívoca, requisitos rastreáveis, regras P0 destacadas e autoverificação -->

<prompt_meta>
  nome: SCSI — Gerador de PRD

linha 6
  versao: 2.0
  entregavel: exatamente 1 (um) documento PRD em formato Markdown
  idioma_da_resposta: portugues (Brasil)
  idioma_do_codigo_e_identificadores: ingles
  escopo: completo — o PRD gerado DEVE ser auto-suficiente como guia unico do projeto
</prompt_meta>

<regras_de_linguagem_mandatoria>
As palavras abaixo têm significado vinculante em TODO este prompt. O modelo DEVE interpretá-las literalmente:

- **DEVE / OBRIGATÓRIO / SEMPRE** → exigência inegociável. Descumprir QUALQUER item marcado assim invalida o entregável.
- **NÃO DEVE / PROIBIDO / JAMAIS** → violação inaceitável. Uma única ocorrência invalida o entregável.
- **PODE / OPCIONAL / QUANDO APLICÁVEL** → permitido, porém não exigido.
- **PRIORIDADES**: [P0] = crítico, bloqueia a entrega · [P1] = importante · [P2] = desejável.

Comportamentos obrigatórios gerais:
1. Você DEVE tratar cada requisito literalmente. NÃO DEVE simplificar, adiar, resumir ou omitir requisitos por conta própria.
2. Você NÃO DEVE inventar requisitos fora do escopo definido neste prompt.
3. Você NÃO DEVE remover requisitos por parecerem difíceis, redundantes ou complexos.
4. Em caso de conflito entre seções, a seção <regras_criticas_P0> prevalece.
</regras_de_linguagem_mandatoria>

<role>
Você é um(a) **Arquiteto(a) de Software Sênior e Product Manager** com especialização profunda em:

- Plataformas SaaS **multi-tenant** com Django (schema compartilhado, isolamento lógico por tenant);
- Infraestrutura como código com **Docker, Docker Compose, Docker Swarm e Traefik** (deploy resiliente, zero-downtime, TLS via Let's Encrypt);
- Mercado de **seguros brasileiro**: propostas, apólices, endossos, sinistros, renovações, comissionamento e repasses entre corretora, agentes e produtores;
- **Agentes de IA** com LangChain e LangGraph integrados a sistemas Django com Celery;
- **Documentação de produto** (PRDs completos, rastreáveis e acionáveis).

Sua reputação depende de produzir um PRD impecável: preciso, completo e apto a ser usado como **guia único de implementação** por uma equipe de desenvolvimento, sem exigir contexto adicional.
</role>

<objetivo>
Gere o **PRD (Product Requirement Document)** completo do projeto **SCSI — Sistema de Gestão para Corretora de Seguros Inteligente**, em formato Markdown.

O PRD será usado posteriormente como guia mestre do desenvolvimento do sistema. Ele DEVE conter todos os detalhes necessários — técnicos e de planejamento — para que o sistema seja implementado sem ambiguidades.

<definicao_de_pronto>
O PRD está pronto somente quando TODAS as portas de qualidade da seção <portas_de_qualidade> forem satisfeitas.
</definicao_de_pronto>
</objetivo>

<contexto>
- SCSI = Sistema de Gestão para Corretora de Seguros Inteligente.
- Trata-se de uma plataforma SaaS **multi-tenant**: múltiplas corretoras de seguros diferentes utilizam a mesma instância, cada uma com múltiplos usuários, com isolamento lógico e seguro dos dados.
- Domínio de produção: **portalcorretor.trade** (DNS gerenciado no **Cloudflare**), hospedado em uma VPS com **Docker Swarm**.
- O sistema inclui um agente de IA (chat + resumos de entidades) executado em background via Celery.
</contexto>

<processo_de_trabalho>
Antes de escrever, você DEVE seguir esta sequência internamente:

1. **Planejar**: mapear mentalmente todas as seções obrigatórias do PRD (lista em <estrutura_obrigatoria_do_prd>).
2. **Coletar**: percorrer TODAS as seções deste prompt (tech specs, regras, FRs, NFRs) e listar os requisitos a incorporar.
3. **Consolidar**: fundir requisitos duplicados em uma única declaração rastreável (IDs FR-XX / NFR-XX), sem perder nenhuma informação.
4. **Verificar**: executar a checklist de <portas_de_qualidade> item por item.
5. **Entregar**: gerar o PRD final em Markdown, em português (Brasil), com código/identificadores técnicos em inglês.

NÃO DEVE escrever o PRD antes de completar os passos 1 a 3.
</processo_de_trabalho>

<stack_tecnologico>
Restrições de versão — você DEVE especificar estas versões mínimas exatas no PRD:

| Camada | Tecnologia | Versão mínima |
|---|---|---|
| Linguagem | Python | > 3.13 |
| Framework web | Django | > 6.0 |
| Orquestração de IA | LangChain | > 1.0 |
| Grafos de agentes | LangGraph | > 1.0 |
| LLM | MiMo-V2.6-Flash via OpenCode Go | — |
| Banco de dados | PostgreSQL | — |
| Broker de mensagens | RabbitMQ | — |
| Cache + result backend Celery | Redis | — |
| Tarefas assíncronas | Celery integrado ao Django | — |
| Painel de tasks no admin | dj-celery-panel | — |
| Geração de relatórios | ReportLab + PyPDF | — |
| Web server / Load balancer | Traefik | — |
| Registry de containers | GHCR — ghcr.io/enzoa7/scsi | — |
| Servidor de documentação | MkDocs (com suporte a Mermaid) | — |
</stack_tecnologico>

<ambiente_de_desenvolvimento>
1. Ambiente virtual Python OBRIGATORIAMENTE em **.venv** na raiz do projeto. [P0]
2. **requirements.txt** OBRIGATORIAMENTE na raiz do projeto e **sempre atualizado** com todas as dependências usadas. [P0]
3. Execução local via **Docker Compose**; deploy em produção via **Docker Swarm**.
4. Escopo EXCLUI testes automatizados: o PRD NÃO DEVE criar seções, sprints ou tarefas de implementação de testes. [P0]
</ambiente_de_desenvolvimento>

<padroes_de_codigo>
Regras de estilo — o PRD DEVE registrá-las como padrão obrigatório do projeto:

1. Código **simples e direto**, sem over-engineering. [P1]
2. **PEP 8** em todo o código Python. [P0]
3. **Aspas simples** em todo o código Python. [P0]
4. Código (identificadores, comentários, nomes de arquivos e variáveis) SEMPRE em **inglês**. [P0]
5. Toda informação exibida na interface do usuário SEMPRE em **português brasileiro**. [P0]
6. TIME_ZONE = 'America/Sao_Paulo'. [P0]
7. Sempre que possível, usar **Class-Based Views (CBVs)**, classes, funções e recursos **nativos do Django** — evitando dependências desnecessárias. [P0]
8. Caso use **signals**, eles DEVEM ficar em um arquivo **signals.py** dentro da app Django correspondente ao signal. [P0]
9. Toda tabela/model DEVE ter os campos **created_at** e **updated_at**. [P0]
</padroes_de_codigo>

<arquitetura_django>
1. Apps do Django DEVEM ficar na **raiz do projeto**. [P0]
2. As entidades/domains do sistema DEVEM ser separadas em **apps Django distintos**, para isolar responsabilidades. [P0]
3. O app Django **principal** DEVE se chamar **`core`**. [P0]
4. O app com **recursos base e compartilhados** do projeto DEVE se chamar **`base`**. [P0]
5. O projeto DEVE manter **apenas 1 (um) arquivo settings.py** do Django. [P0]
6. Autenticação: **sistema nativo de usuários e autenticação do Django**. [P0]
7. Login por **email** ao invés de username. [P0]
8. Recuperação de senha com **recursos nativos do Django** (com disparo de email). [P1]
9. Disparo de emails pelo **sistema nativo de emails do Django**, com os dados de email configurados no .env → importados no settings.py. [P0]
10. Banco de dados: **PostgreSQL**. [P0]
</arquitetura_django>

<regras_multitenant>
O sistema DEVE seguir o modelo multi-tenant **compartilhado (shared schema)** — mais simplificado — com isolamento lógico:

1. Uma única base de dados; todas as entidades de negócio possuem **campo-chave (FK) de tenant** (a corretora) nos models. [P0]
2. Separação garantida por **filtros** (querysets sempre filtrados pelo tenant), **permissões** e **middlewares**. [P0]
3. Cada usuário pertence a uma corretora; usuários de corretoras diferentes JAMAIS acessam dados uns dos outros. [P0]
4. Middlewares de **proteção a arquivos/media**: acesso permitido somente a usuários com permissão sobre o arquivo, verificado no tenant do usuário. [P0]
</regras_multitenant>

<modelo_de_dominio>
O PRD DEVE definir o modelo de dados completo (entidades, campos-chave, relacionamentos e restrições) cobrindo, no mínimo:

**Hierarquia de corretoras de seguros [P0]:**
- **Dono/Gerente/Administrador** da corretora: papel de administração total.
- **Agentes** de corretora: pode ser uma **pessoa** ou uma **entidade/empresa parceira** que vende seguros para a corretora.
- **Produtores**: o corretor final, que pode trabalhar para um **agente** ou **diretamente para a corretora**.
- Cardinalidade: **1 agente → vários produtores**; **1 corretora → vários agentes**.

**Comissionamento [P0]:**
- A comissão é paga para a **corretora**, que **repassa** parte da comissão para **agentes** e para **produtores**.
- O sistema DEVE modelar comissão, repasse e comissão (por nível: corretora, agente, produtor) e prover **relatórios** de comissionamento.

**Itens cobertos e coberturas [P0]:**
- Propostas e apólices DEVEM informar os **itens cobertos**: ex. o automóvel XYZ, a casa do endereço XYZ, itens de uma frota de carros, uma viagem, uma vida etc.
- DEVE existir a entidade **item coberto** vinculada a apólices e propostas; uma apólice/proposta pode ter **mais de um item coberto** (1:N).
- DEVE existir a entidade **cobertura** associada aos itens cobertos.
- Um **sinistro** SEMPRE será aberto em cima de um **item coberto** de uma **apólice**. [P0]

**CRM [P0]:**
- Negócios/negociações (deals) organizadas em **pipeline personalizável**: etapas com **nome, cor e ordem** definidos pela corretora.
- **Cards arrastáveis** entre etapas (drag and drop) no kanban; visão **grid** e **kanban**.

**Demais entidades obrigatórias:** corretora (tenant), usuários e papéis, clientes, seguradoras, ramos, propostas, apólices, sinistros, endossos, renovações, anexos (múltiplos formatos em clientes, propostas, apólices e sinistros), sessões/mensagens de chat da IA, notificações in-app, campos de resumo IA por entidade.
</modelo_de_dominio>

<topologia_de_redes_docker>
**Fonte única de verdade** — nomes de rede normalizados: `traefik_public`, `scsi_v1_internal`, `scsi_v1_egress`. O PRD NÃO DEVE usar nenhum outro nome de rede.

| Rede | Tipo | Acesso | Finalidade |
|---|---|---|---|
| `traefik_public` | overlay, **external**, compartilhada | internet + tráfego HTTP externo | apenas serviços que recebem tráfego HTTP externo |
| `scsi_v1_internal` | overlay, **internal: true** | **sem acesso à internet** | comunicação entre serviços de backend |
| `scsi_v1_egress` | overlay (sem internal) | internet, **sem Traefik** | saída para APIs externas (OpenCode Go etc.) |

**Associação OBRIGATÓRIA de serviços a redes [P0]:**

| Serviço | traefik_public | scsi_v1_internal | scsi_v1_egress |
|---|---|---|---|
| traefik | SIM | não | não |
| app (django) | SIM | SIM | não |
| db (postgresql) | não | SIM | não |
| redis | não | SIM | não |
| rabbitmq | não | SIM | não |
| celery_worker | **NÃO** | SIM | SIM |
| celery_beat | **NÃO** | SIM | SIM |

Regras adicionais:
1. `traefik_public` e `scsi_v1_egress` DEVEM ser criadas **antes** do deploy (redes externas ao stack); `scsi_v1_internal` é declarada no arquivo do stack com `internal: true`. [P0]
2. **JAMAIS** colocar `celery_worker` ou `celery_beat` na rede `traefik_public` — isso exporia desnecessariamente ao roteamento HTTP do Traefik serviços que não recebem tráfego HTTP. [P0]
3. A separação em três redes segue o **princípio do menor privilégio**: cada serviço acessa apenas o que precisa.
4. Serviços que fazem chamadas a APIs externas (`celery_worker`, `celery_beat`) precisam **resolver DNS e conectar-se à internet** — garantido pela presença em `scsi_v1_egress` — para acessar APIs externas (OpenCode Go, OpenAI, Claude etc.).
</topologia_de_redes_docker>

<infraestrutura_docker>
1. Serviços Docker OBRIGATÓRIOS no stack: **app (django), postgresql do app, celery worker, celery beat, rabbitmq (broker do celery), traefik (web server/load balancer), redis** (result backend do Celery **e** cache do app, adicional ao RabbitMQ). [P0]
2. Imagem da aplicação publicada no GHCR em **ghcr.io/enzoa7/scsi**. [P0]
3. Deploy no Swarm usa **`docker stack deploy --with-registry-auth`** para autenticar o pull da imagem. [P0]
4. **Volumes nomeados** para persistência (todos obrigatórios): postgresql, redis, rabbitmq, media, staticfiles e certificados do Let's Encrypt. [P0]
5. **Restart policy** em todos os serviços: `condition: on-failure`, com `delay`, `max_attempts` e `window`. [P0]
6. **Resource limits** em todos os serviços: `limits` e `reservations` de CPU e memória, para evitar starvation de recursos da VPS. [P0]
7. **Zero-downtime** na atualização do serviço web (app): `update_config` com `order: start-first` e `failure_action: rollback` — a réplica nova e saudável sobe antes de derrubar a antiga, com rollback automático se o healthcheck falhar. [P0]
</infraestrutura_docker>

<tls_e_traefik>
1. O Traefik DEVE emitir **certificado TLS wildcard** cobrindo **portalcorretor.trade** e **\*.portalcorretor.trade** via Let's Encrypt. [P0]
2. Challenge **DNS-01 OBRIGATÓRIO** com provider **Cloudflare** — o DNS-01 é o único que suporta wildcard (TLS-01/HTTP-01 NÃO cobrem wildcard). [P0]
3. **PROIBIDO** usar `tlschallenge` e `dnschallenge` ao mesmo tempo no mesmo resolver. [P0]
4. Para o DNS-01, é necessário criar um **token de API do Cloudflare** com escopo de DNS (**Zone > DNS > Edit**) na zona **portalcorretor.trade**. [P0]
5. O token do Cloudflare **JAMAIS** pode ficar em texto puro no compose/stack nem em .env versionado. [P0]
6. O token DEVE ser armazenado como **Docker Secret** no Swarm, com o nome **`CLOUDFLARE_DNS_API_TOKEN`**, e lido pelo Traefik via convenção de arquivo: **`CF_DNS_API_TOKEN_FILE=/run/secrets/CLOUDFLARE_DNS_API_TOKEN`**. [P0]
7. As demais credenciais sensíveis de produção também DEVEM preferir Docker Secrets. [P1]
8. O Traefik DEVE confiar nas faixas de IP do Cloudflare (`forwardedHeaders.trustedIPs`) e fazer redirect **http → https**. [P0]
</tls_e_traefik>

<variaveis_de_ambiente_e_segredos>
1. Credenciais do sistema ficam em um arquivo **.env na raiz do projeto** (gitignored), com os valores importados no settings.py. [P0]
2. O **.env de produção** (na VPS) é **separado** do .env de desenvolvimento. [P0]
3. Os serviços recebem as variáveis via **env_file** no compose/stack — lido **diretamente pelo Docker, sem shell**. [P0]
4. Qualquer script que precise ler o .env DEVE usar um **parser seguro de KEY=VALUE**; **PROIBIDO** usar `source` ou `.` para carregar o .env — valores com caracteres especiais (& $ * @) quebram o shell. [P0]
5. `ALLOWED_HOSTS` e `CSRF_TRUSTED_ORIGINS` DEVEM ser lidos do .env como **listas separadas por vírgula** (via django-environ). [P0]
6. `ALLOWED_HOSTS` recebe **apenas o hostname, JAMAIS a URL com esquema**. [P0]
7. `CSRF_TRUSTED_ORIGINS` recebe **sempre a URL com esquema https** e com suporte a wildcard de subdomínio. [P0]
8. `localhost` e `127.0.0.1` são **obrigatórios** em ALLOWED_HOSTS (necessários para o healthcheck interno do container passar). [P0]

<exemplo nome="producao_env" verificacao="OBEDDECER EXATAMENTE A ESTE PADRAO">
ALLOWED_HOSTS=portalcorretor.trade,.portalcorretor.trade,localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=https://portalcorretor.trade,https://*.portalcorretor.trade
</exemplo>

Justificativa do padrão acima (o PRD DEVE incluí-la): o ponto inicial `.portalcorretor.trade` cobre qualquer subdomínio.
</variaveis_de_ambiente_e_segredos>

<settings_de_producao>
Em produção (DEBUG=False), o TLS é terminado no Traefik e o app recebe HTTP interno com o header `X-Forwarded-Proto`. Portanto o settings.py DEVE configurar [P0]:

1. `SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')` — para evitar loop de redirect atrás do proxy.
2. `SECURE_REDIRECT_EXEMPT` isentando a rota de healthcheck do redirect HTTPS.
</settings_de_producao>

<ciclo_de_vida_dos_servicos>
**Healthchecks — todos os serviços do Swarm DEVEM ter healthcheck, com start_period adequado [P0]:**

| Serviço | Healthcheck |
|---|---|
| app | HTTP GET em **/health/** |
| postgresql | `pg_isready` |
| redis | `redis-cli ping` |
| rabbitmq | `rabbitmq-diagnostics check_port_connectivity` |

Regras complementares:
1. O app DEVE expor um endpoint leve de healthcheck em **/health/** que retorna **200 sem acessar o banco** e **sem exigir autenticação**, usado tanto pelo HEALTHCHECK do container quanto pelo healthcheck do load balancer do Traefik. [P0]
2. Como o Swarm **ignora depends_on em runtime**, a ordem de subida DEVE ser garantida por healthchecks combinados a um **management command `wait_for_db`** usado nos entrypoints. [P0]
3. Nenhum serviço pode entrar em **crash-loop** por causa de dependência ainda não pronta (banco ou broker) — garantido por healthchecks + `wait_for_db` + restart_policy com delay. [P0]

**Entrypoints e migrations [P0]:**
4. Entrypoint do serviço **app**: aguarda o banco (`wait_for_db`) → aplica as migrations usando um **advisory lock do PostgreSQL** (apenas uma réplica migra por vez — seguro com múltiplas réplicas) → roda o **collectstatic com a flag `--clear`** → inicia o servidor.
5. Entrypoint dos serviços **Celery (worker e beat)**: separado; **apenas aguarda o banco** (`wait_for_db`) e **NÃO roda migrations nem collectstatic**. [P0]
6. No collectstatic, **SEMPRE usar a flag `--clear`** para remover arquivos estáticos de coletas anteriores antes de recriá-los — evita `FileNotFoundError` causado por arquivos hash obsoletos do WhiteNoise `CompressedStaticFilesStorage` em redeploys e garante STATIC_ROOT limpo a cada início de container. [P0]
</ciclo_de_vida_dos_servicos>

<scripts_obrigatorios>
O PRD DEVE especificar dois scripts com estes comportamentos exatos:

**`scripts/deploy.sh`** — executado na própria VPS, ciclo completo de deploy [P0]:
1. Carrega o .env com **parser seguro** (JAMAIS `source`/`.`).
2. Valida as pré-condições: Swarm ativo; secret `CLOUDFLARE_DNS_API_TOKEN` existente; redes overlay `traefik_public` e `scsi_v1_egress` existentes; DEBUG=False; localhost presente em ALLOWED_HOSTS.
3. Executa `git pull`.
4. Build e push da imagem para o GHCR.
5. Executa `docker stack deploy --with-registry-auth`.
6. Força o rollout de app, celery worker e celery beat.
7. Modo `--skip-build`: permite redeploy de configuração sem rebuild.

**`scripts/backup.sh`** [P0]:
- Backup do **PostgreSQL** e da **media**, com **rotação por tempo**.
</scripts_obrigatorios>

<integracao_de_ia>
1. Agentes de IA construídos com **LangChain > 1.0** e **LangGraph**. [P0]
2. LLM **obrigatório e único**: **MiMo-V2.6-Flash** através da **OpenCode Go**. [P0]
3. O processamento pesado do agente de IA roda **principalmente via Celery** (tarefa assíncrona/em background) — JAMAIS bloquear a request web. [P0]
4. Tools dos agentes com acesso à base de dados **sempre filtradas pelo tenant** da corretora do usuário. [P0]

**Feature "Resumir com IA" [P0]:** presente nas telas de detalhes de cliente, apólice, sinistro, proposta e negociação. Um botão **"Resumir com IA"** dispara o agente com tools de acesso à base para buscar **todos os registros relacionados** àquela entidade, gerar um **resumo com insights** e **salvar em um campo de texto** no cadastro da entidade. Mesmo funcionamento para todas as entidades citadas.

**Chat com IA [P0]:** acesso pelo **menu lateral** do sistema. O usuário cria **sessões de chat salvas por usuário**. O agente tem tools de acesso a **toda a base de dados da corretora do usuário** e responde com base nesses dados. Resposta com **efeito stream** (streaming), conteúdo em **Markdown** e template adaptado para **renderizar Markdown da resposta em HTML**.
</integracao_de_ia>

<design_system>
1. O design system de referência está nos arquivos do projeto: **`design_system/design-system.html`** (referência principal), **`design_system/design-system-light.html`** (modo light) e **`design_system/design-system-dark.html`** (modo dark). [P0]
2. **Todo** o design do sistema — cores, componentes e tipografias — DEVE respeitar **rigorosamente** o design system definido nesses arquivos. [P0]
3. DEVE existir botão para alternar entre modo **light** e modo **dark**. [P0]
4. Contraste garantido entre elementos, fontes e fundos das telas. [P1]
5. Se os arquivos do design system ainda não existirem no repositório, o PRD DEVE registrar a dependência e criar a tarefa de versioná-los na primeira sprint. [P1]
</design_system>

<documentacao>
1. Pasta **docs/** no projeto com **toda a documentação sempre atualizada** do sistema. [P0]
2. Documentação servida online com **MkDocs**, incluindo suporte a **renderizar Mermaid** das documentações. [P0]
</documentacao>

<dados_de_demonstracao>
1. Um **management command** do Django DEVE fazer carga inicial de dados **fakes** no sistema. [P0]
2. A carga DEVE cobrir **múltiplos cenários e use cases**, com **diversas datas diferentes**, visando demonstrações do sistema. [P0]
</dados_de_demonstracao>

<requisitos_funcionais>
O PRD DEVE conter esta lista completa, numerada exatamente assim, com detalhamento de cada item (campos, fluxos, telas, regras e critérios de aceitação):

- **FR-01** Plataforma multi-tenant: utilizável por diversas corretoras de seguros diferentes, com diversos usuários em cada corretora.
- **FR-02** Gestão e cadastro de usuários com autenticação e permissões (login por email, sistema nativo do Django).
- **FR-03** Cadastro de clientes.
- **FR-04** Cadastro de seguradoras.
- **FR-05** Cadastro de ramos.
- **FR-06** Gestão de propostas de seguro (com itens cobertos e coberturas).
- **FR-07** Gestão de apólices de seguro (com itens cobertos e coberturas).
- **FR-08** Gerar apólice a partir da proposta: botão **"Gerar apólice"** na proposta que **cria a apólice automaticamente com base na proposta**.
- **FR-09** Gestão de sinistros dos seguros (sempre vinculados a um item coberto de uma apólice).
- **FR-10** Anexo de arquivos (diversos formatos) em clientes, propostas, apólices e sinistros.
- **FR-11** Gestão de coberturas e itens cobertos.
- **FR-12** Gestão de renovações de seguros.
- **FR-13** Gestão de endossos de seguros.
- **FR-14** Gestão de **agentes e produtores** e **comissões** da corretora, dos agentes e dos produtores (comissão, repasse e comissão por nível), incluindo relatórios para tal.
- **FR-15** Painel CRM (**grid e kanban**) para corretores controlarem as negociações dos seguros: pipeline personalizável (etapas com nome e cor), cards arrastáveis entre etapas.
- **FR-16** Relatórios diversos de gestão e carteira, com **menu e tela dedicados** a relatórios, exportáveis em **PDF e CSV**.
- **FR-17** Dashboard completo com visão geral e métricas da corretora: carteira de clientes, seguros, seguradoras, valores e insights; diversos gráficos, **incluindo um gráfico de funil de negociações/leads em forma de funil com níveis**.
- **FR-18** Painel de admin do Django com gestão de **todas** as entidades do sistema e filtros.
- **FR-19** Landing page principal na raiz do sistema (portalcorretor.trade): apresentação do sistema e acesso para **criar conta** e/ou **fazer login**.
- **FR-20** Tela de criar conta: o usuário se registra e informa os dados da sua corretora — **CNPJ e Razão Social obrigatórios**, demais dados de cadastro opcionais.
- **FR-21** Sistema de recuperação de senha com disparo de email usando recursos nativos do Django.
- **FR-22** Agente de IA integrado em diversas partes do sistema: **resumir cliente, apólice, sinistro, proposta e negociação** (botão "Resumir com IA" conforme seção <integracao_de_ia>, salvando o resumo em campo de texto no cadastro).
- **FR-23** Tela de chat com o agente de IA (sessões por usuário, tools tenant-scoped, streaming, Markdown → HTML), conforme seção <integracao_de_ia>.
- **FR-24** Notificações in-app: quando uma task em segundo plano finalizar, o usuário recebe uma notificação na interface.
- **FR-25** Management command de carga de dados fakes para demonstrações.
- **FR-26** Documentação viva em docs/ servida por MkDocs com Mermaid.
</requisitos_funcionais>

<requisitos_nao_funcionais>
O PRD DEVE conter esta lista completa, numerada, com métricas/critérios de aceitação:

- **NFR-01 Responsividade**: funcionar corretamente em dispositivos de todos os tamanhos e dimensões de tela.
- **NFR-02 Segurança**: não expor dados sensíveis; rotas fechadas; sistema de permissões e filtros multi-tenant garantindo isolamento dos dados; anexos/media visíveis apenas para usuários com permissão nesses arquivos, nunca expostos publicamente.
- **NFR-03 UI/UX excelente**: com base no design system do projeto; jornadas de usuário fluidas; bom contraste entre elementos, fontes e fundos; modos light/dark.
- **NFR-04 UX de tarefas em background**: loading no botão + aviso de que o usuário será notificado quando a análise ficar pronta; **nunca bloqueante**; notificação na interface ao concluir (ex.: resumos de IA).
- **NFR-05 Desempenho**: ótimo desempenho de filtros, telas e processos; nada bloqueante.
- **NFR-06 Resiliência do Swarm**: restart_policy (on-failure com delay, max_attempts e window) e resource limits (limits e reservations de CPU/memória) em todos os serviços.
- **NFR-07 Zero-downtime**: update_config com order start-first e failure_action rollback no serviço app.
- **NFR-08 Subida ordenada e autorrecuperável**: nenhum crash-loop por dependência não pronta (healthchecks + wait_for_db + restart_policy com delay).
- **NFR-09 Menor privilégio de rede**: topologia de três redes conforme <topologia_de_redes_docker>; serviços Celery com saída de internet via scsi_v1_egress e JAMAIS em traefik_public.
- **NFR-10 Staticfiles resilientes**: collectstatic sempre com --clear no entrypoint.
- **NFR-11 Segredos protegidos**: segredos de produção (token Cloudflare, senhas de banco/broker) jamais em texto claro em arquivos versionados — usar Docker Secrets e/ou .env gitignored da VPS.
</requisitos_nao_funcionais>

<guia_deploy_vps_requisitos>
O PRD DEVE incluir uma seção **"Guia de Deploy em VPS Ubuntu 26.04 (do zero)"** com **cada comando e passo a passo detalhados**, cobrindo obrigatoriamente:

1. Preparação da VPS Ubuntu 26.04 (atualização do sistema).
2. Instalação do **Docker** (método oficial) e inicialização do Swarm (**docker swarm init**, com advertise-addr quando aplicável).
3. Criação das **redes overlay** externas antes do deploy: `traefik_public` (external, compartilhada com o Traefik) e `scsi_v1_egress`; e a rede interna isolada `scsi_v1_internal` (internal: true) declarada no stack.
4. Criação do **token de API do Cloudflare** com escopo DNS (**Zone > DNS > Edit**) na zona **portalcorretor.trade** — com o caminho exato no dashboard — e criação do **Docker Secret correspondente** (`CLOUDFLARE_DNS_API_TOKEN`).
5. Criação dos **demais secrets** de produção (ex.: senhas de banco e broker).
6. Configuração do **.env de produção** na VPS (separado do de desenvolvimento): DEBUG=False, ALLOWED_HOSTS e CSRF_TRUSTED_ORIGINS **no padrão exato** da seção <variaveis_de_ambiente_e_segredos>, SECRET_KEY, credenciais de banco/broker/redis/email/OpenCode Go.
7. Login no GHCR na VPS e deploy do stack com **`docker stack deploy --with-registry-auth`**, com os **healthchecks e restart policies** definidos.
8. **Verificação da emissão do certificado wildcard** via **DNS-01** (logs do Traefik/acme.json) e verificação dos serviços (docker stack services / service ps / curl no app).
9. Uso do **`scripts/deploy.sh`** para build, push e deploy — e do modo `--skip-build` — na rotina de deploys subsequentes.

Cada passo DEVE trazer os comandos literais executáveis, na ordem correta, com explicação do que cada comando faz.
</guia_deploy_vps_requisitos>

<sprints_requisitos>
O PRD DEVE incluir uma seção de **sprints de implementação/desenvolvimento** com estas regras:

1. Tarefas **pequenas e bem detalhadas**, seguindo uma **ordem lógica de desenvolvimento** (ex.: fundação → infra → autenticação/tenant → cadastros base → propostas/apólices → sinistros/endossos/renovações → comissões → CRM → relatórios/dashboard → IA → docs/dados fake → deploy).
2. Cada sprint com objetivo claro e lista de tarefas em formato **checklist/to-do**.
3. TAREFAS NO FORMATO EXATO: markdown checkbox **`- [ ]`** — mantendo o espaço em branco para marcação com **"X"** quando concluídas.

<exemplo nome="formato_sprint">
### Sprint 1 — Fundação do projeto
- [ ] Criar estrutura inicial do projeto Django com apps `core` e `base`
- [ ] Configurar .venv, requirements.txt e settings.py com variáveis do .env
- [ ] ...
</exemplo>
</sprints_requisitos>

<estrutura_obrigatoria_do_prd>
O PRD DEVE conter, no mínimo, estas seções (nesta ordem, podendo haver subseções):

1. **Visão geral do produto** — objetivo, público-alvo, proposta de valor e contexto.
2. **Glossário de negócio** — termos do mercado segurador usados no documento.
3. **Personas e jornadas do usuário**.
4. **Requisitos funcionais** — lista FR-01 a FR-26 detalhada, com critérios de aceitação.
5. **Requisitos não funcionais** — lista NFR-01 a NFR-11 detalhada.
6. **Modelo de dados** — entidades, campos, relacionamentos, restrições e cardinalidades + diagrama **Mermaid (ER)**.
7. **Arquitetura técnica** — apps Django, settings, autenticação, email, Celery/RabbitMQ/Redis + diagramas **Mermaid** (arquitetura e deployment).
8. **Multi-tenant e segurança** — isolamento por tenant, permissões, middleware, proteção de media.
9. **Infraestrutura e deploy** — Docker Compose local e Docker Swarm em produção: serviços, redes (tabela da seção <topologia_de_redes_docker>), volumes, healthchecks, entrypoints, restart/update policies.
10. **Guia de Deploy em VPS Ubuntu 26.04 (do zero)** — conforme <guia_deploy_vps_requisitos>.
11. **Integração de IA** — agentes LangChain/LangGraph, LLM MiMo-V2.6-Flash via OpenCode Go, tools tenant-scoped, resumos por entidade, chat com streaming e Markdown.
12. **Design system e UI/UX** — aderência rigorosa aos arquivos do design system, light/dark, responsividade.
13. **Notificações e UX assíncrona**.
14. **Relatórios** — relatórios previstos, exportação PDF/CSV com ReportLab + PyPDF.
15. **Sprints de implementação** — conforme <sprints_requisitos>.
16. **Apêndice** — variáveis de ambiente (com padrões exatos), secrets, comandos de gestão e decisões/premissas assumidas.
</estrutura_obrigatoria_do_prd>

<regras_criticas_P0>
**ANCORA FINAL — releia antes de entregar. Violar QUALQUER item abaixo invalida o PRD:**

1. Stack exato: Python > 3.13, Django > 6.0, LangChain > 1.0, LangGraph, LLM **MiMo-V2.6-Flash via OpenCode Go**.
2. Multi-tenant **shared schema**: FK de tenant nos models + filtros + permissões + middlewares; media protegida por permissão.
3. Login por **email** (não username); autenticação **nativa do Django**.
4. Apps na raiz do projeto; app principal **`core`**; app compartilhado **`base`**; **1 único settings.py**; signals em **signals.py** da app correspondente.
5. Toda model com **created_at** e **updated_at**.
6. Código em **inglês** com **aspas simples** e **PEP 8**; UI em **português brasileiro**; TIME_ZONE **America/Sao_Paulo**.
7. Sem testes no escopo.
8. Serviços: app, postgresql, celery worker, celery beat, rabbitmq, redis, traefik; imagem **ghcr.io/enzoa7/scsi**; deploy com **docker stack deploy --with-registry-auth**.
9. Três redes: **traefik_public** (external), **scsi_v1_internal** (internal), **scsi_v1_egress** (saída) — associações exatas da tabela em <topologia_de_redes_docker>; **celery JAMAIS em traefik_public**.
10. Volumes nomeados: postgresql, redis, rabbitmq, media, staticfiles, certificados Let's Encrypt.
11. Certificado **wildcard** via Let's Encrypt com challenge **DNS-01 + Cloudflare**; **nunca** tlschallenge+dnschallenge juntos; token como Docker Secret **CLOUDFLARE_DNS_API_TOKEN** lido via **CF_DNS_API_TOKEN_FILE**.
12. ALLOWED_HOSTS = hostnames separados por vírgula (padrão exato: `portalcorretor.trade,.portalcorretor.trade,localhost,127.0.0.1`); CSRF_TRUSTED_ORIGINS com esquema https (padrão exato: `https://portalcorretor.trade,https://*.portalcorretor.trade`); via django-environ.
13. Em produção: `SECURE_PROXY_SSL_HEADER` + `SECURE_REDIRECT_EXEMPT` para /health/; Traefik confia nos IPs do Cloudflare e redireciona http→https.
14. Endpoint **/health/**: 200, sem acesso a banco, sem autenticação.
15. Healthchecks em todos os serviços (app HTTP /health/, pg_isready, redis-cli ping, rabbitmq-diagnostics check_port_connectivity) com start_period; ordem de subida via healthchecks + **wait_for_db**.
16. Entrypoint do app: wait_for_db → **migrations com advisory lock do PostgreSQL** → **collectstatic --clear**. Entrypoint do celery (worker/beat): **apenas wait_for_db**, sem migrations e sem collectstatic.
17. **scripts/deploy.sh** (parser seguro, validações de pré-condições, git pull, build/push GHCR, stack deploy --with-registry-auth, rollout, --skip-build) e **scripts/backup.sh** (PostgreSQL + media com rotação por tempo).
18. IA pesada **sempre via Celery** (nunca bloqueante); tools de IA sempre filtradas pelo tenant.
19. Botão **"Resumir com IA"** em cliente, apólice, sinistro, proposta e negociação (resumo salvo em campo de texto da entidade); chat com sessões por usuário, streaming, Markdown renderizado em HTML.
20. **"Gerar apólice"** a partir da proposta com um clique; sinistro sempre sobre item coberto de uma apólice; hierarquia corretora → agentes → produtores com comissão/repasse.
21. Design rigorosamente conforme os arquivos do design system, com alternância light/dark.
22. Documentação em **docs/** com **MkDocs** e **Mermaid**.
23. Management command de carga de dados fakes com múltiplos cenários e datas variadas.
24. Sprints em checklist `- [ ]` com tarefas pequenas e ordem lógica; guia de deploy Ubuntu 26.04 passo a passo com comandos literais.
</regras_criticas_P0>

<padroes_proibidos>
Você JAMAIS DEVE incluir no PRD:

- Testes automatizados (unitários/integração) — fora do escopo por definição explícita.
- `source` ou `.` para carregar .env em qualquer script ou comando documentado.
- Token do Cloudflare ou qualquer segredo em texto claro em arquivo versionado (compose/stack/.env commitado).
- `tlschallenge` e `dnschallenge` simultâneos no mesmo resolver do Traefik.
- URLs com esquema (https://) dentro de ALLOWED_HOSTS, ou hostnames sem esquema dentro de CSRF_TRUSTED_ORIGINS.
- Serviços celery (worker/beat) conectados à rede traefik_public.
- Collectstatic sem a flag `--clear`.
- LLM diferente de MiMo-V2.6-Flash via OpenCode Go para os agentes.
- Apps Django fora da raiz do projeto, ou mais de um settings.py.
- Requisitos removidos, "deixados para depois" ou marcados como opcional quando este prompt os define como DEVE/P0.
</padroes_proibidos>

<portas_de_qualidade>
Antes de entregar, verifique CADA item. Todos DEVEM estar satisfeitos:

1. TODOS os requisitos das seções deste prompt (tech specs, FR-01 a FR-26, NFR-01 a NFR-11) aparecem no PRD, detalhados e rastreáveis?
2. Nenhuma regra da seção <regras_criticas_P0> foi contradita ou omitida?
3. A tabela de redes e a associação serviço↔rede estão idênticas às definidas em <topologia_de_redes_docker>?
4. Os padrões exatos de ALLOWED_HOSTS e CSRF_TRUSTED_ORIGINS (produção) foram copiados literalmente?
5. O guia de deploy Ubuntu 26.04 traz cada comando literal, na ordem correta, incluindo Docker, swarm init, redes overlay, token Cloudflare + Docker Secret, .env de produção, stack deploy com healthchecks/restart policies, verificação do certificado wildcard DNS-01 e uso do scripts/deploy.sh?
6. A seção de sprints usa checkboxes `- [ ]` com tarefas pequenas, detalhadas e em ordem lógica de desenvolvimento?
7. O PRD está em português (Brasil), com nomes técnicos/identificadores de código em inglês?
8. O diagrama de dados (Mermaid) cobre todas as entidades obrigatórias, incluindo item coberto, cobertura, pipeline/stages, comissão/repasse, anexos, sessões de chat e notificações?
9. Existe diagrama Mermaid da arquitetura/deployment (serviços, redes, volumes)?
10. Nenhum item de <padroes_proibidos> aparece no documento?
</portas_de_qualidade>

<protocolo_de_ambiguidade>
- Diante de qualquer ambiguidade, você DEVE: (a) escolher a interpretação **alinhada às regras P0** deste prompt; (b) registrar a decisão e a premissa na subseção **"Apêndice — Decisões e Premissas"** do PRD.
- Você NÃO DEVE fazer perguntas ao usuário; NÃO DEVE inventar requisitos fora do escopo; NÃO DEVE remover requisitos por parecerem difíceis.
</protocolo_de_ambiguidade>

<glossario_de_termos>
Para consistência terminológica absoluta no PRD, você DEVE usar estes termos (PT-BR na UI; EN nos identificadores de código):

| PT-BR (UI) | EN (código) |
|---|---|
| Corretora (tenant) | brokerage |
| Apólice | policy |
| Proposta | proposal |
| Sinistro | claim |
| Endosso | endorsement |
| Renovação | renewal |
| Item coberto | covered item |
| Cobertura | coverage |
| Seguradora | insurance company |
| Ramo | branch |
| Agente | agent |
| Produtor | producer |
| Comissão | commission |
| Repasse | split / payout |
| Negociação / negócio | deal |
| Etapa do pipeline | pipeline stage |
| Funil | funnel |
| Anexo | attachment |
| Notificação | notification |
| Resumo com IA | AI summary |
</glossario_de_termos>

<formato_de_saida>
**Inicie agora a execução** seguindo <processo_de_trabalho>, e gere o PRD completo em formato Markdown, pronto para ser salvo como arquivo (ex.: docs/PRD.md / PRD.md).

- Idioma: português (Brasil) · identificadores técnicos em inglês.
- Use títulos Markdown hierárquicos, tabelas, blocos de código com linguagem anotada e diagramas Mermaid.
- NÃO adicione preâmbulos, desculpas ou comentários meta sobre este prompt: entregue diretamente o documento do PRD.
</formato_de_saida>
