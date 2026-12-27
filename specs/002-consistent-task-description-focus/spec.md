# Feature Specification: Consistência no foco da descrição ao criar tarefas

**Feature Branch**: `[002-consistent-task-description-focus]`

**Created**: `2026-12-27`

**Status**: Draft

**Input**: Quero um comportamento padrão na criação de tarefas, seja na janela aberta ou com o atalho de criação de tarefa rápida. Quando pressionar Tab enquanto o foco estiver no título da tarefa, quero sempre ter um campo de descrição possível. Atualmente, acho que isso já funciona em alguns cenários da tarefa rápida, mas isso precisa ficar consistente. Todas as outras funcionalidades devem se manter inalteradas. Além disso, na tarefa rápida, não quero o botão colar da área de transferência, já que posso fazer isso com Ctrl+V, de forma mais simples que um botão. De toda forma, se colar com Ctrl+V também deve acionar a funcionalidade de obter informações do link, caso ele seja colado, já que não quero links como título da tarefa, que serão sempre organizados na descrição, que é uma funcionalidade já presente.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Avançar do título para a descrição (Priority: P1)

Como usuário do TaskList, quero que a tecla Tab leve o foco do título da tarefa para o campo de
descrição em qualquer fluxo de criação, para que eu possa informar a descrição sem depender do modo
de criação utilizado.

**Why this priority**: A navegação por teclado é o caminho principal de criação e precisa ser
previsível tanto na janela aberta quanto na criação rápida.

**Independent Test**: Abrir a criação pela janela principal e pelo atalho rápido, focar o título,
pressionar Tab e confirmar que o foco chega ao campo de descrição.

**Acceptance Scenarios**:

1. **Given** o usuário iniciou a criação de uma tarefa pela janela aberta e o foco está no título,
   **When** o usuário pressiona Tab, **Then** o foco passa para o campo de descrição e o campo fica
   disponível para entrada.
2. **Given** o usuário iniciou a criação rápida de uma tarefa e o foco está no título, **When** o
   usuário pressiona Tab, **Then** o foco passa para o campo de descrição e o campo fica disponível
   para entrada.
3. **Given** o usuário está em qualquer um dos dois fluxos de criação, **When** o foco está no título
   e o usuário pressiona Tab, **Then** o comportamento não muda a entrada já digitada no título.

---

### User Story 2 - Colar links pela tecla de atalho na criação rápida (Priority: P1)

Como usuário da criação rápida, quero remover o botão de colar da área de transferência e continuar
colando com Ctrl+V, para que a interface fique mais simples sem perder a capacidade de inserir
conteúdo.

**Why this priority**: A remoção do botão só é aceitável se o atalho continuar oferecendo a mesma
capacidade de entrada e o tratamento especial de links permanecer disponível.

**Independent Test**: Abrir a criação rápida, verificar a ausência do botão de colar, copiar um texto
e um link e confirmar o resultado de cada ação ao usar Ctrl+V.

**Acceptance Scenarios**:

1. **Given** a criação rápida está aberta, **When** o usuário observa os controles disponíveis,
   **Then** não existe botão para colar conteúdo da área de transferência.
2. **Given** o usuário copiou texto comum e está no título da criação rápida, **When** pressiona
   Ctrl+V, **Then** o texto é inserido no título como antes.
3. **Given** o usuário copiou um link e está no título da criação rápida, **When** pressiona Ctrl+V,
   **Then** o título original permanece intacto e o conteúdo informado pelo link é organizado na
   descrição.

---

### User Story 3 - Preservar os demais comportamentos de criação (Priority: P2)

Como usuário do TaskList, quero que a padronização do foco e a remoção do botão não alterem outras
funcionalidades existentes, para que criar tarefas continue funcionando como antes.

**Why this priority**: A alteração deve ser limitada ao fluxo de foco e ao controle de colar na
criação rápida.

**Independent Test**: Executar os principais fluxos de criação que não foram alterados e comparar os
resultados com o comportamento anterior.

**Acceptance Scenarios**:

1. **Given** o usuário cria uma tarefa pela janela aberta, **When** informa título e descrição e
   conclui a criação, **Then** a tarefa é criada com os dados informados.
2. **Given** o usuário cria uma tarefa rápida sem usar colagem, **When** informa título e descrição e
   conclui a criação, **Then** a tarefa é criada com os dados informados.
3. **Given** o usuário usa outro recurso de criação ou edição não mencionado nesta especificação,
   **When** conclui a ação, **Then** o comportamento permanece inalterado.

---

### Edge Cases

- O título já contém texto quando o usuário pressiona Tab; o texto deve ser preservado.
- O campo de descrição não deve ficar oculto ou indisponível após o avanço por Tab.
- Ctrl+V é usado em um campo que não seja o título da criação rápida; o comportamento padrão desse
  campo deve permanecer inalterado.
- O conteúdo da área de transferência é um link inválido ou incompleto; o sistema deve tratar o
  conteúdo sem transformar o link em título.
- A área de transferência contém texto que apenas se parece com um link; o sistema deve aplicar a
  mesma regra de reconhecimento já existente para links.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema DEVE apresentar o campo de descrição como destino do avanço por Tab quando o
  foco estiver no título da tarefa na criação pela janela aberta.
- **FR-002**: O sistema DEVE apresentar o campo de descrição como destino do avanço por Tab quando o
  foco estiver no título da tarefa na criação rápida.
- **FR-003**: O avanço por Tab do título para a descrição DEVE preservar o título já informado.
- **FR-004**: O campo de descrição DEVE permanecer disponível para entrada após o foco chegar até ele.
- **FR-005**: A criação rápida NÃO DEVE apresentar um botão para colar conteúdo da área de
  transferência.
- **FR-006**: A criação rápida DEVE continuar permitindo colar conteúdo pelo atalho Ctrl+V.
- **FR-007**: Quando Ctrl+V colar um link no título da criação rápida, o sistema DEVE aplicar o
  tratamento existente de obtenção de informações do link.
- **FR-008**: Links colados na criação rápida NÃO DEVEM substituir o título original da tarefa.
- **FR-009**: As informações obtidas de um link colado na criação rápida DEVEM ser organizadas na
  descrição da tarefa.
- **FR-010**: O comportamento de criação, edição e outras funcionalidades não mencionadas nesta
  especificação DEVE permanecer inalterado.

### Key Entities *(include if feature involves data)*

- **Tarefa em criação**: Conteúdo temporário composto por título e descrição durante o fluxo de
  criação.
- **Título da tarefa**: Campo de entrada de texto no qual o usuário digita ou cola conteúdo.
- **Descrição da tarefa**: Campo de entrada que recebe o texto informado pelo usuário e as
  informações organizadas a partir de links.
- **Conteúdo da área de transferência**: Texto ou link copiado pelo usuário e inserido por Ctrl+V.
- **Informações do link**: Dados obtidos pelo tratamento já existente para links colados.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Em 100% das verificações nos dois fluxos de criação, pressionar Tab com o foco no título
  leva o foco ao campo de descrição sem apagar o título.
- **SC-002**: Em 100% das verificações da criação rápida, o controle de colar da área de transferência
  está ausente e Ctrl+V continua inserindo texto no campo ativo.
- **SC-003**: Em 100% das verificações com um link válido copiado, Ctrl+V na criação rápida resulta em
  informações do link organizadas na descrição e preserva o título original.
- **SC-004**: Pelo menos 95% dos usuários de teste concluem a criação por cada fluxo sem precisar
  mudar de método ou consultar ajuda.
- **SC-005**: Nenhum comportamento não relacionado ao foco da descrição ou ao botão de colar sofre
  regressão durante os testes de criação e edição existentes.

## Assumptions

- A criação pela janela aberta e a criação rápida compartilham a regra de que o campo de descrição
  é o destino esperado após o título.
- O tratamento existente para reconhecer links e obter suas informações continua sendo usado.
- Ctrl+V mantém o comportamento padrão de colagem nos campos onde não há tratamento especial de
  link.
- O botão de colar da área de transferência existe somente na criação rápida e será removido desse
  fluxo, sem alteração em outras telas.
- A criação rápida continua permitindo edição do título e da descrição antes de concluir a tarefa.
