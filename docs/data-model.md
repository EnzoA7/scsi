# Modelo de dados

O banco usa schema compartilhado. Corretoras (`Brokerage`) são tenants; quase todos os registros comerciais estendem `TenantModel`, que fornece `brokerage`, `created_at` e `updated_at`. `User` também pertence a uma corretora, exceto superusuários da plataforma. Chat e notificações pertencem a usuários.

## Relacionamentos principais

```mermaid
erDiagram
    Brokerage ||--o{ User : possui
    Brokerage ||--o{ Client : possui
    Brokerage ||--o{ InsuranceCompany : possui
    Brokerage ||--o{ Branch : possui
    Brokerage ||--o{ Agent : possui
    Brokerage ||--o{ Producer : possui
    Agent o|--o{ Producer : lidera
    Client ||--o{ Deal : interessado
    Pipeline ||--|{ PipelineStage : organiza
    PipelineStage ||--o{ Deal : classifica
    Deal ||--o{ DealStageHistory : registra
    Client ||--o{ Proposal : solicita
    Deal o|--o{ Proposal : origina
    InsuranceCompany ||--o{ Proposal : cota
    Branch ||--o{ Proposal : classifica
    Proposal ||--o{ CoveredItem : protege
    Proposal o|--o| Policy : converte
    Client ||--o{ Policy : segurado
    InsuranceCompany ||--o{ Policy : subscreve
    Branch ||--o{ Policy : classifica
    Policy ||--o{ CoveredItem : protege
    CoveredItem ||--o{ Coverage : detalha
    Policy ||--o{ Claim : recebe
    CoveredItem ||--o{ Claim : objeto
    Policy ||--o{ Endorsement : altera
    Policy ||--o{ Renewal : renova
    Policy ||--o| Commission : gera
    Commission ||--o{ CommissionSplit : distribui
    User ||--o{ ChatSession : mantém
    ChatSession ||--o{ ChatMessage : contém
    User ||--o{ Notification : recebe
```

## Regras do domínio

- `CoveredItem` pertence a **exatamente uma** proposta ou apólice. `Coverage` pertence a um item coberto.
- Sinistros ligam apólice e item coberto, e a validação exige que o item pertença à apólice informada.
- `Policy` pode ter uma proposta de origem; a conversão mantém cliente, seguradora, ramo, agente e produtor consistentes.
- Uma apólice gera no máximo um registro de `Commission`; `CommissionSplit` associa um agente ou um produtor, nunca os dois no mesmo repasse.
- Cada corretora tem no máximo um pipeline padrão. O pipeline inicial possui etapas ordenadas com cores e sinalizadores de ganho/perda.
- `Attachment` usa relação genérica limitada a clientes, propostas, apólices e sinistros; o tenant do arquivo e do objeto deve coincidir.
- `ChatSession`/`ChatMessage` são por usuário, sem FK direta para corretora; `Notification` também é direcionada ao usuário.

## Modelo tenant-aware

```mermaid
classDiagram
    class TimeStampedModel {
      created_at
      updated_at
    }
    class TenantModel {
      brokerage_id
    }
    class Brokerage {
      name
      cnpj
      is_active
    }
    class User {
      email
      role
      brokerage_id
    }
    TimeStampedModel <|-- TenantModel
    TimeStampedModel <|-- Brokerage
    Brokerage "1" --> "0..*" TenantModel : tenant
    Brokerage "1" --> "0..*" User : membership
```

Este diagrama é uma visão de domínio, não uma substituição das migrations. Confira os models e constraints antes de alterar uma relação.
