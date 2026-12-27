# Contrato de interação: criação de tarefas

Este contrato descreve os comportamentos observáveis da criação pela janela principal e pelo atalho
rápido. Não há API de rede ou biblioteca pública envolvida.

## Campos e foco

### Criação pela janela principal

- Ao iniciar a criação, o campo de título recebe foco.
- Quando o foco está no título e o usuário pressiona Tab, o foco passa ao campo de descrição.
- O texto já informado no título permanece intacto.
- O campo de descrição fica disponível para entrada.
- Ao concluir, a tarefa é criada na lista selecionada com o título e a descrição informados.

### Criação rápida

- Ao iniciar a criação, o campo de título recebe foco.
- Quando o foco está no título e o usuário pressiona Tab, o foco passa ao campo de descrição.
- O texto já informado no título permanece intacto.
- O campo de descrição fica disponível para entrada.
- Ao concluir, a tarefa é criada na lista Principal com o título e a descrição informados.

## Área de transferência

### Controles

- O diálogo de criação rápida não apresenta o botão `Colar da área de transferência`.
- O atalho Ctrl+V continua disponível no campo de título.
- Ctrl+V em outro campo mantém o comportamento padrão desse campo.

### Texto comum

- Ctrl+V no título insere o texto comum no título conforme o comportamento do controle.
- O texto não é enviado para a descrição.

### Link válido

- Ctrl+V no título reconhece URLs sem espaços que começam com `http://`, `https://` ou `www.`.
- A URL `www.` é normalizada com `https://`.
- A URL não substitui o título original.
- A URL é registrada na descrição, sem duplicação da mesma linha.
- A obtenção do título da página continua assíncrona.
- Quando o título é obtido, ele substitui a URL no título apenas se o título ainda estiver com o valor da
  URL.
- Se o título não puder ser obtido, a URL permanece registrada na descrição, o título original é
  restaurado quando o campo ainda contém a URL temporária e a mensagem informa a falha sem apresentar
  sucesso enganoso.

## Comportamentos preservados

- Cancelar não cria tarefa.
- Enter no título continua concluindo o diálogo conforme o comportamento existente.
- Edição, priorização, movimentação, conclusão e persistência fora da criação não mudam.
- O botão de colar permanece inexistente apenas no diálogo rápido; outros usos de colagem não são
  alterados.
