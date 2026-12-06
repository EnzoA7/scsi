# Instruções de desenvolvimento

## Antes de implementar
- Consulte o PRD e os critérios de aceite da sprint em andamento.
- Inspecione o código relacionado e siga os padrões já usados no projeto.

## Implementação
- Mantenha as alterações dentro do escopo da sprint.
- Não edite arquivos gerados diretamente.
- Se houver dúvida ou conflito com o PRD, explique antes de assumir.

## Comentários
- Escreva comentários úteis para explicar intenção, justificativas ou restrições que não sejam óbvias pelo código; evite comentários redundantes.
- Mantenha os comentários corretos e atualizados quando o código mudar. Comentários que contradizem o código são piores do que nenhum comentário.
- Redija comentários como frases completas, claras e compreensíveis, começando com letra maiúscula e terminando com ponto, sem alterar a grafia de identificadores.
- Em comentários de bloco, indente no mesmo nível do código relacionado e use `# ` no início de cada linha. Separe parágrafos com uma linha contendo apenas `#`.
- Use comentários inline com moderação. Separe-os do comando por pelo menos dois espaços e escreva `# ` antes do comentário.
- Em Python, escreva comentários e docstrings em inglês, conforme a PEP 8.
- Escreva docstrings para módulos, funções, classes e métodos públicos. Use aspas triplas duplas (`"""`); para docstrings de uma linha, mantenha abertura e fechamento na mesma linha e termine a frase com ponto.
- Em docstrings com várias linhas, comece com uma linha-resumo concisa, deixe uma linha em branco e então acrescente detalhes. Coloque as aspas de fechamento em uma linha própria.
- Descreva, quando aplicável, o comportamento, argumentos, valores retornados, efeitos colaterais, exceções e restrições de uso. Para métodos privados, docstrings não são obrigatórias; documente o comportamento quando não for óbvio.

## Validação
- Execute os testes e verificações relevantes e informe os comandos usados.
- Para validar JavaScript neste workspace, use o Node instalado no Ubuntu/WSL por um shell interativo (`bash -ic`), por exemplo `wsl.exe -d Ubuntu --cd <caminho-Wsl-do-repositório> --exec bash -ic 'node --check <arquivo.js>'`. O comando direto `wsl.exe --exec node` pode não carregar o `PATH` configurado pelo gerenciador de versões.
- Se não conseguir executar alguma validação, diga qual e por quê.

## Entrega
- Resuma o que foi feito e liste arquivos ou áreas principais alteradas.
