# Plano de implementação: foco consistente da descrição ao criar tarefas

**Branch**: `002-consistent-task-description-focus` | **Data**: 2026-12-27 |
**Spec**: [spec.md](./spec.md)

**Entrada**: Especificação da feature em
`specs/002-consistent-task-description-focus/spec.md`.

## Resumo

Padronizar a criação de tarefas para que o título leve o foco explicitamente ao campo de descrição
quando o usuário pressiona Tab, tanto no fluxo da janela principal quanto no atalho rápido. A criação
rápida deixará de mostrar o botão de colar, mas continuará aceitando Ctrl+V no título e reutilizará o
tratamento existente de links. A alteração ficará limitada à interface de criação e aos testes de
regressão; o formato de persistência das tarefas não mudará.

## Contexto técnico

**Linguagem/Versão**: Python 3.13.

**Dependências principais**: NVDA, wxPython fornecido pelo NVDA, `threading` da biblioteca padrão e
funções locais de captura do título da página.

**Armazenamento**: Nenhuma alteração. Tarefas continuam em `taskListData.json` no perfil do NVDA,
com título em `text` e descrição em `notes`.

**Testes**: `unittest`, verificações Ruff, Pyright e `prek`; testes de interface com NVDA serão
executados manualmente no fluxo completo.

**Plataforma alvo**: Windows com Python 3.13 e NVDA compatível com a versão mínima declarada.

**Tipo de projeto**: Complemento global do NVDA com interface wxPython.

**Metas de desempenho**: Não há meta numérica. O tratamento de links deve continuar assíncrono e não
bloquear a entrada do usuário.

**Restrições**: Acessibilidade por teclado, privacidade local, strings públicas em pt-BR, compatibilidade
com NVDA e Python 3.13, alteração pequena e preservação dos comportamentos não relacionados.

**Escala/escopo**: Um diálogo de criação compartilhado ou reaproveitado, um handler de teclado e testes
focados em criação, foco e colagem.

## Verificação da Constituição

| Princípio / restrição | Estado | Aplicação ao plano |
|---|---|---|
| Acessibilidade NVDA | Conforme | Tab será tratado explicitamente e o foco chegará ao campo de descrição; os rótulos existentes serão preservados. |
| Dados locais e privacidade | Conforme | Nenhuma rede nova é criada; a obtenção de título de link continua sendo a operação externa já existente. |
| Integração nativa com NVDA | Conforme | Usar wxPython e os padrões locais do diálogo; não criar API ou dependência nova. |
| Testes e regressões | Conforme | Cobrir foco, preservação do título, Ctrl+V, reconhecimento de links e ausência do botão. |
| Legibilidade e escopo pequeno | Conforme | Reutilizar o diálogo e o tratamento de link existentes; evitar abstrações além das necessárias. |
| pt-BR e nomenclatura | Conforme | Manter rótulos e mensagens públicas em pt-BR. |
| Manifesto, docs e pacote | Conforme | Não há mudança de metadados, empacotamento ou compatibilidade. |

**Resultado do gate inicial**: PASS. Não há mudança de persistência, dependência, plataforma ou
contrato público além da interação de criação.

## Estrutura do repositório

```text
addon/
└── globalPlugins/
    └── TaskList/
        └── __init__.py
tests/
└── unit/
    └── test_tasklist_identity.py
specs/002-consistent-task-description-focus/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
└── contracts/
    └── user-interaction.md
```

**Decisão de estrutura**: Projeto de complemento único. A implementação será concentrada em
`addon/globalPlugins/TaskList/__init__.py`, que contém os dois fluxos de criação. Os testes focados
serão adicionados a `tests/unit/` sem criar módulos ou infraestrutura novos.

## Fase 0: Pesquisa

As decisões técnicas estão consolidadas em [research.md](./research.md). Não há esclarecimento técnico
pendente:

- O fluxo da janela principal deve oferecer título e descrição, preservando a criação na lista selecionada.
- Os dois fluxos devem compartilhar o mesmo contrato de foco e colagem.
- O atalho Ctrl+V será interceptado somente no título; em outros controles, o comportamento padrão
  continua intacto.
- O reconhecimento de link, a obtenção assíncrona do título e a organização da URL na descrição serão
  reutilizados.

## Fase 1: Design

### Modelo de dados

[data-model.md](./data-model.md) descreve os dados temporários do diálogo e confirma que `text` e
`notes` continuam sendo os campos persistidos da tarefa.

### Contrato de interação

[contracts/user-interaction.md](./contracts/user-interaction.md) registra o destino de Tab, o
comportamento de Ctrl+V e a ausência do botão de colar.

### Validação

[quickstart.md](./quickstart.md) contém comandos automatizados e cenários manuais no NVDA para provar
o foco, a colagem, o tratamento de links e a ausência de regressões.

## Gate após o design

**Resultado**: PASS. O design mantém o formato persistido, não introduz dependência ou rede nova,
preserva os controles não relacionados e define testes observáveis para cada requisito central.

## Complexity Tracking

Nenhuma violação da Constituição exige justificativa. O plano mantém uma única alteração de interface
e reutiliza os mecanismos já presentes no plugin.
