# Validação: foco consistente da descrição

## Pré-requisitos

- Windows com Python 3.13 disponível por meio do `uv`.
- Dependências de desenvolvimento restauradas com `uv sync`.
- NVDA compatível com a versão mínima declarada para validação manual.
- Complemento TaskList carregado no NVDA ou pacote construído e instalado.

## Verificações automatizadas

Na raiz do repositório, executar:

```powershell
uv run python -m unittest discover -s tests -v
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run prek run --all-files
```

Resultado esperado:

- Os testes unitários terminam sem falhas.
- Ruff, Pyright e `prek` não apresentam erros novos.
- Os testes focados comprovam a presença do handler de Tab, o handler de Ctrl+V no título, a ausência
  do botão de colar e a reutilização da regra de links.

## Cenário 1: Tab na criação pela janela principal

1. Abrir a janela principal do TaskList.
2. Iniciar uma nova tarefa na lista selecionada.
3. Digitar `Título preservado` no campo de título.
4. Pressionar Tab.

Resultado esperado:

- O foco passa ao campo de descrição.
- `Título preservado` permanece no título.
- A descrição aceita entrada.
- Concluir cria a tarefa na lista selecionada com o título e a descrição.

## Cenário 2: Tab na criação rápida

1. Executar o atalho de criação rápida.
2. Digitar `Título rápido` no campo de título.
3. Pressionar Tab.

Resultado esperado:

- O foco passa ao campo de descrição.
- `Título rápido` permanece no título.
- A descrição aceita entrada.
- Concluir cria a tarefa na lista Principal.

## Cenário 3: botão ausente e Ctrl+V com texto

1. Abrir a criação rápida.
2. Confirmar que não existe botão `Colar da área de transferência`.
3. Copiar `Texto comum`.
4. Focar o título e pressionar Ctrl+V.

Resultado esperado:

- O texto é inserido no título.
- A descrição não recebe o texto.

## Cenário 4: Ctrl+V com link

1. Copiar uma URL válida, por exemplo `https://example.com`.
2. Abrir a criação rápida e focar o título.
3. Pressionar Ctrl+V.

Resultado esperado:

- A URL não substitui o título original.
- A URL é registrada na descrição.
- O título recebe o título da página quando a obtenção tiver sucesso.
- Se a obtenção falhar, a URL continua na descrição, o título original permanece intacto e o sistema
  informa a falha.

## Cenário 5: Ctrl+V fora do título

1. Abrir a criação rápida.
2. Copiar texto comum.
3. Focar a descrição e pressionar Ctrl+V.

Resultado esperado:

- O comportamento padrão do campo de descrição permanece intacto.
- Não há tratamento especial de link nesse campo.

## Regressão

1. Criar, editar, priorizar, mover, concluir e reabrir tarefas pelos fluxos existentes.
2. Cancelar criação pelo diálogo principal e pelo diálogo rápido.
3. Confirmar que o formato dos dados persistidos e os demais controles não mudaram.

Resultado esperado:

- Nenhum comportamento não mencionado sofre regressão.
- A criação cancelada não salva tarefa.
