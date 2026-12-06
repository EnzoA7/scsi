# Dados de demonstração

O management command `load_fake_data` cria dados sintéticos para dashboards, relatórios e jornadas de demonstração. Ele não apaga registros. A carga padrão cria três corretoras e um conjunto mensal de dados cobrindo os últimos 24 meses; a execução repetida reutiliza os registros identificados pelo namespace `Demonstração SCSI`.

## Executar

```bash
docker compose run --rm -T app python manage.py load_fake_data
```

Opções:

```bash
docker compose run --rm -T app python manage.py load_fake_data --brokerages 2 --months 24
docker compose run --rm -T app python manage.py load_fake_data --help
```

`--brokerages` aceita de 1 a 20 tenants e `--months`, de 1 a 60 meses. Por segurança, se `DEBUG=False`, o comando exige `--force`; não use essa opção em produção. As contas geradas começam com senha inutilizável. Para habilitar uma conta localmente, defina uma senha interativamente:

```bash
docker compose run --rm app python manage.py changepassword demo.owner.01@example.test
```

Há contas de owner, agent e producer por corretora (`demo.<papel>.<número>@example.test`). O comando não altera a senha de uma conta que já exista.

## Cenários incluídos

- Variação entre pessoa física/jurídica, seguradoras e ramos.
- Propostas convertidas, enviadas e recusadas em datas mensais distintas.
- Apólices ativas e vencidas, itens cobertos, coberturas e anexos privados de texto.
- Sinistros em diferentes estados; endossos e renovações pendentes, agendados, concluídos ou cancelados.
- Comissões da corretora e repasses a agente/produtor, com estados pendentes e pagos.
- Negócios distribuídos por todas as etapas do pipeline, com histórico de movimentação.
- Sessões e mensagens Markdown de chat e notificações para os usuários sintéticos.

Os CNPJs são gerados sinteticamente com dígitos verificadores válidos. Os documentos pessoais dos clientes permanecem vazios; nenhum dado real é copiado para a carga.

## Observações

- Execute apenas em banco local ou ambiente de demonstração que possa receber registros sintéticos.
- Anexos de demonstração são gravados no storage privado configurado em `MEDIA_ROOT`.
- Para voltar ao estado anterior, não use limpeza global do banco. Faça a restauração do backup adequado ou remova manualmente somente os dados do namespace de demonstração após conferir dependências.
