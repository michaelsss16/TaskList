# Modelo de dados: foco consistente da descrição

Este recurso não adiciona campos persistidos nem altera o formato de `taskListData.json`.

## Tarefa em criação

Estado temporário mantido pelo diálogo enquanto o usuário informa uma tarefa.

| Campo | Tipo | Regra |
|---|---|---|
| `título` | texto | Conteúdo digitado ou colado no campo de título. Um link válido não permanece como título. |
| `descrição` | texto | Conteúdo digitado ou colado no campo de descrição; recebe a URL registrada pelo tratamento de link. |

Os dois campos são usados para criar uma tarefa ao concluir o diálogo.

## Tarefa persistida

| Campo | Tipo | Regra |
|---|---|---|
| `text` | texto | Recebe o título final da tarefa. |
| `notes` | texto | Recebe a descrição final da tarefa. |

O restante dos campos da tarefa (`priority`, `created_at`, `completed_at`, `origin_list`) continua
sendo criado e normalizado pelas funções existentes.

## Estado do conteúdo da área de transferência

| Valor | Resultado |
|---|---|
| Texto comum | Inserido no título ativo. |
| Link direto válido | URL registrada na descrição; título recebe o título da página quando obtido. |
| Link inválido ou incompleto | Tratado pela regra existente sem transformar o conteúdo em título. |

## Transições relevantes

1. O usuário inicia a criação e o título recebe foco.
2. Tab no título move o foco para a descrição.
3. Ctrl+V no título lê a área de transferência.
4. Texto comum substitui ou insere o conteúdo no título conforme o comportamento padrão do controle.
5. Link válido registra a URL na descrição e inicia a obtenção assíncrona do título.
6. Ao concluir, `text` e `notes` são usados para criar a tarefa na lista correspondente ao fluxo.
