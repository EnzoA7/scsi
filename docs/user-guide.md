# Guia de uso

O acesso começa pelo login por email. O menu e os registros visíveis dependem do papel associado ao usuário e da corretora; não compartilhe credenciais entre tenants.

## Preparar a corretora (owner)

1. Cadastre seguradoras e ramos em **Catálogos**.
2. Cadastre agentes e produtores em **Gestão da corretora** e configure os percentuais de repasse necessários.
3. Crie ou localize clientes; use a busca e os filtros para abrir a ficha e manter contatos e observações atualizados.
4. Revise as etapas do pipeline padrão ou crie um pipeline apropriado à operação da corretora.

## Acompanhar uma oportunidade

1. Crie uma negociação no kanban e mova-a entre as etapas conforme o atendimento avança. A grade oferece uma visão tabular com filtros adicionais.
2. Registre cliente, seguradora, ramo, responsável e valor estimado quando conhecidos.
3. Gere uma proposta a partir da negociação ou crie-a pela lista de propostas.
4. Na proposta, selecione cliente, seguradora, ramo e responsáveis; registre os itens cobertos e suas coberturas.
5. Ao aprovar a proposta, use **Gerar apólice** para converter os dados. A ação cria a apólice e registra a comissão e os repasses aplicáveis.

## Administrar apólices e pós-venda

- Consulte apólices por status, ramo, seguradora e período; mantenha vigência e responsáveis corretos.
- Registre um sinistro na apólice e selecione um item coberto daquela mesma apólice.
- Registre endossos para alterações contratuais e use **Renovações** para acompanhar a data prevista, o novo prêmio e o status.
- Anexe documentos a clientes, propostas, apólices ou sinistros pela respectiva tela de detalhes. Os arquivos são privados e o download exige permissão.

## Indicadores e colaboração

- O **Painel** mostra indicadores da corretora ou dos registros atribuídos ao papel.
- **Relatórios** oferecem filtros e exportação CSV/PDF. Confira os filtros ativos antes de exportar.
- A área de comissões apresenta a visão permitida ao papel: owner administra as comissões da corretora; agentes e produtores consultam seus repasses.
- O sino exibe notificações; tarefas demoradas indicam que haverá uma notificação ao concluir.
- O **Chat com IA** mantém sessões por usuário e responde com base nos dados permitidos à corretora. O streaming depende do worker, do Redis e da configuração do provedor de IA; não envie dados sensíveis que não sejam necessários.

## Papéis e visibilidade

| Papel | Foco do menu |
|---|---|
| `owner` | Gestão da corretora, catálogo, operação, comissões gerais e relatórios. |
| `agent` | Operação da equipe, seus repasses e relatórios permitidos. |
| `producer` | Carteira atribuída, suas comissões e relatórios permitidos. |

As permissões efetivas são aplicadas no servidor, não apenas pela presença ou ausência de um item no menu. Para testar painéis com conteúdo sintético, consulte [Dados de demonstração](operations/fake-data.md).
