# SCSI

Documentação técnica e operacional do **Sistema de Corretoras de Seguros Inteligente**.

O SCSI é uma aplicação Django multi-tenant para gestão de corretoras, clientes, propostas, apólices, sinistros, comissões e relacionamento comercial. Esta documentação acompanha o código e o `PRD.md`; em caso de divergência, confirme o comportamento nos models, views e configurações atuais.

## Comece por aqui

- [Arquitetura](architecture.md): componentes, isolamento por corretora e fluxos assíncronos.
- [Deploy](deploy.md): ambiente local e publicação deste site.
- [Variáveis de ambiente](environment.md): configuração segura por ambiente.
- [Design system](design-system.md): referência visual e padrões de interface.
- [Modelo de dados](data-model.md): entidades e relacionamentos Mermaid.
- [Guia de uso](user-guide.md): fluxo operacional por papel.
- [Dados de demonstração](operations/fake-data.md): carga repetível para dashboards e jornadas.
- [Backup e restore](operations/backup-restore.md): cópia de banco e arquivos privados e recuperação.

## Princípios importantes

1. Dados de negócio pertencem a uma corretora (`brokerage`) e devem permanecer isolados entre tenants.
2. Arquivos anexados são privados; o acesso passa pela view autenticada e autorizada, nunca por URL pública de media.
3. Segredos não devem ser incluídos nesta documentação, no repositório ou na saída de comandos.
4. A referência canônica da interface é `design_system/design-system.html`.
5. Diagramas Mermaid nesta documentação são mantidos como código-fonte junto às páginas que os explicam.
