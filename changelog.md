# Histórico de versões

## v1.5.1 - 2026-12-27

- Preserva o título original ao colar um link quando não é possível obter o título da página.
- Inverte os atalhos globais: `NVDA+J` abre a janela do TaskList e `NVDA+Shift+J` anuncia as tarefas recentes.

## v1.5.0 - 2026-12-12

- Aprimora recorrências com opções diárias, semanais e mensais, controles contextuais e ordenação automática.

## v1.4.0 - 2026-12-08

- Unifica a criação rápida e a captura contextual no atalho `NVDA+Alt+J`.
- Usa o texto selecionado como título da tarefa e registra o link e o título da janela ativa nas notas.
- Sem texto selecionado, abre o diálogo de criação com os campos de tarefa e notas vazios.
- Permite revisar e editar as notas de contexto antes de salvar a tarefa.

## v1.1.3 - 2026-12-03

- Remove a dica automática de atalhos ao abrir a janela do TaskList.

## v1.1.2 - 2026-12-01

- Adiciona salvamento automático com debounce para reduzir a perda de alterações recentes.
- Melhora o foco e a elevação dos diálogos, incluindo a seleção da tarefa após movimentação entre listas.
- Repete o anúncio de tarefas nos limites da lista e diferencia os earcons conforme a prioridade.
- Aprimora a criação rápida e o anúncio das tarefas recentes.

## v1.1.1 - 2026-11-29

- Unifica a cópia, colagem, importação e exportação no formato Markdown.
- Adiciona colagem de tarefas pela área de transferência com `Ctrl+V`.
- Preserva prioridades, notas e status de conclusão ao importar ou exportar tarefas.
- Permite importar e exportar listas em arquivos `.md` e `.txt`, incluindo múltiplas listas.

## v1.1.0 - 2026-11-29

- Substitui os atalhos globais por combinações baseadas na tecla J.
- Adiciona criação rápida de tarefas a partir do texto selecionado.
- Atualiza a ajuda e a documentação dos gestos globais.

## v1.0.0 - 2026-11-29

- Publica a versão estável do complemento TaskList para gerenciamento de tarefas no NVDA.
- Permite criar, editar e excluir tarefas e notas, definir prioridades e concluir ou reabrir atividades.
- Organiza tarefas em listas, com movimentação por posição, busca, atalhos de teclado e comandos globais.
- Adiciona exportação para texto ou Markdown, importação de arquivos `.txt` e cópia de tarefas ou listas.
- Preserva os dados localmente em `taskListData.json`, mantém backup automático e suporta formatos legados.
- Migra a identidade pública, o manifesto, a documentação e os comandos do complemento para TaskList.
