# Pesquisa de planejamento: foco consistente da descrição

Este planejamento não encontrou decisões técnicas pendentes. As escolhas abaixo foram verificadas
contra o código e a configuração atuais do repositório.

## Fluxos de criação

- **Decisão**: A criação pela janela principal deve usar o mesmo diálogo de título e descrição que o
  atalho rápido, mas deve manter a tarefa na lista selecionada.
- **Motivo**: O código atual já possui `QuickAddTaskDialog` com os dois campos. O fluxo da janela
  principal usa `wx.TextEntryDialog`, que não possui campo de descrição e não pode satisfazer o contrato
  solicitado.
- **Alternativas consideradas**: Manter dois diálogos separados e copiar a lógica de foco. Rejeitada
  porque duplicaria comportamento e permitiria divergência.

## Destino do Tab

- **Decisão**: Interceptar Tab no título e chamar explicitamente `notesTextCtrl.SetFocus()`.
- **Motivo**: A ordem padrão de tabulação do wxPython pode variar com a composição do diálogo e não
  oferece uma garantia estável para o contrato de acessibilidade.
- **Alternativas consideradas**: Confiar na ordem padrão ou usar `Navigate()`. Rejeitada porque o
  requisito exige um destino específico e previsível.

## Ctrl+V no título

- **Decisão**: Interceptar Ctrl+V apenas no título e reutilizar uma função comum de tratamento do
  conteúdo da área de transferência.
- **Motivo**: O handler atual do botão contém a regra de reconhecimento de links e a obtenção assíncrona
  do título. A remoção do botão exige que essa regra continue disponível pelo atalho.
- **Alternativas consideradas**: Manter o botão oculto ou acionar o handler do botão por Ctrl+V.
  Rejeitada porque o botão deve ser removido e o atalho precisa ter uma função de teclado clara.

## Reconhecimento e organização de links

- **Decisão**: Manter a regra existente: strings sem espaços que começam com `http://`, `https://` ou
  `www.` são tratadas como links; URLs `www.` recebem `https://`; a URL é registrada na descrição e o
  título recebe o título da página quando disponível. Se a obtenção falhar, o título anterior é
  restaurado.
- **Motivo**: A especificação exige que o tratamento já existente continue em uso e que links não sejam
  usados como título.
- **Alternativas consideradas**: Criar uma nova regra de reconhecimento ou usar uma biblioteca de URL.
  Rejeitada por ampliar o escopo e alterar resultados já conhecidos.

## Interface e persistência

- **Decisão**: Remover apenas o botão de colar do diálogo rápido e manter os demais controles, nomes,
  mensagens e ações existentes.
- **Motivo**: O requisito pede uma interface mais simples sem mudar o fluxo de conclusão ou edição.
- **Alternativas consideradas**: Remover também o handler ou desabilitar o botão. Rejeitadas porque
  o handler precisa continuar disponível para Ctrl+V e o botão deve estar ausente.

- **Decisão**: Não mudar o modelo persistido. O título continua em `text` e a descrição em `notes`.
- **Motivo**: O recurso altera somente o modo de entrada e o foco; nenhum novo campo ou migração é
  necessário.
- **Alternativas consideradas**: Persistir estado temporário do diálogo ou criar um novo tipo de tarefa.
  Rejeitadas por serem desnecessárias e contrárias ao escopo pequeno.

## Testes

- **Decisão**: Adicionar testes unitários focados ao código-fonte e ao comportamento do handler,
  usando os padrões de teste existentes, e validar o fluxo completo manualmente no NVDA.
- **Motivo**: Os testes atuais não têm infraestrutura de wxPython/NVDA completa. Os testes unitários
  podem provar a presença das ligações e a separação das regras; o teste manual prova o foco real,
  anúncios e navegação.
- **Alternativas consideradas**: Criar uma nova infraestrutura de UI automatizada. Rejeitada porque
  o repositório não possui essa infraestrutura e o custo excederia o escopo.
