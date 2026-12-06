# Design system

## Referência canônica

`design_system/design-system.html` é a referência visual versionada. Ela usa o shell Duralux e recursos locais em `design_system/refs/duralux/`; preserve esses caminhos ao alterar a referência.

O produto usa português brasileiro, componentes Bootstrap e classes Duralux. A interface tem shell autenticado com navegação lateral, topbar, breadcrumb e área principal, com alternância light/dark persistida por usuário.

## Tipografia e hierarquia

- Títulos de página usam o padrão `h5` com espaçamento de título.
- Títulos de cards usam `.card-title`; títulos de seção usam hierarquia `h6` e peso semibold/bold.
- Métricas usam `.fs-4`; rótulos e conteúdo usam `.fs-13`, `.fs-12` e `.fs-11`; textos auxiliares pequenos usam `.fs-10` e `.fs-9`.
- Textos longos em tabelas e cards devem usar truncamento de uma ou duas linhas quando necessário.

## Cores e estados

O azul primário da referência é `#3454D1` (também usado como cor inicial das etapas do pipeline). Use as classes semânticas do tema — `primary`, `success`, `warning`, `danger`, `info` e `dark` — em vez de cores isoladas:

| Significado | Padrão visual |
|---|---|
| Ação/etapa em andamento | `primary` ou `bg-soft-primary` |
| Concluído/ativo | `success` ou `bg-soft-success` |
| Atenção/pendência | `warning` ou `bg-soft-warning` |
| Erro/rejeição | `danger` ou `bg-soft-danger` |
| Informação | `info` ou `bg-soft-info` |
| Neutro | `bg-gray-*` e `text-muted` |

Badges suaves comunicam status sem competir com o conteúdo. Estados de proposta, apólice, sinistro e pipeline devem preservar o significado semântico, inclusive no tema escuro.

## Componentes e layout

- **Botões:** primário para a ação principal, outline/light para ações secundárias e variantes semânticas para situações específicas; ícones Feather acompanham texto quando ajudam a compreensão.
- **Formulários:** `form-control`, `form-select`, labels visíveis, estados disabled/read-only, erros próximos ao campo e grupos de busca/filtro responsivos.
- **Cards e KPIs:** `.card`, `.card-header`, `.card-body`, números destacados e indicadores de progresso quando houver uma proporção real.
- **Tabelas:** `.table-responsive`, cabeçalho claro, status em badge e ações alinhadas à direita; todas as listas devem manter paginação e adaptação móvel.
- **Navegação:** sidebar por papel, topbar, breadcrumbs e estados ativos; não exponha links de módulos sem permissão.
- **Feedback:** modais para confirmação, toast para retorno breve, empty states e skeletons para carregamento.
- **Ícones:** Feather, seguindo a família usada na referência e acompanhados de texto acessível quando forem ações.

## Composição, movimento e ícones

- **Shell:** sidebar fixa à esquerda, topbar fixa no topo e conteúdo principal em `nxl-container` / `nxl-content`, com page header e breadcrumb.
- **Grid:** quatro KPIs em `.col-xxl-3 .col-md-6`, conteúdo com sidebar no padrão 8+4 e cards em três colunas quando a densidade permitir. Use gutters e breakpoints Bootstrap, sem larguras rígidas fora de componentes demonstrativos.
- **Cards:** `.stretch .stretch-full` mantém alturas alinhadas; organize ações no `card-header-action` e use `card-footer` para paginação ou métricas complementares.
- **Movimento:** transição de largura da sidebar, hover suave em botões e linhas (`.table-hover`), transições nativas de dropdown e alternância de tema. Prefira animações breves e não bloqueantes.
- **Ícones:** classes `.feather-*`, agrupadas por navegação, ações de topo, estado/dados e direção. Os ícones são apoio visual, não substitutos isolados de rótulos.

## Responsividade e acessibilidade

Siga o layout mobile-first da referência e evite scroll horizontal da página. Tabelas podem rolar dentro de seu contêiner responsivo. Preserve foco visível, labels acessíveis, contraste AA e informação semântica que não dependa apenas de cor. Verifique ambos os temas e os breakpoints usados pelo design system.

A seção de gráficos do HTML de referência demonstra ApexCharts; use a biblioteca já adotada pelos dashboards do projeto e não introduza outra dependência somente para reproduzir o exemplo.
