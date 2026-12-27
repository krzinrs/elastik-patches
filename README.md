# Patches da comunidade do Elastik

Este repo é a loja da comunidade do Elastik.
Cada patch é um arquivo JSON de dado declarativo: o app mostra as units no
detalhe antes de instalar, instala desligado e só pede acesso ao app alvo
quando o usuário liga o patch.

## Como publicar

1. Faça um fork deste repo.
2. Crie **um arquivo** em `patches/<seu-usuario-do-github>/<nome-do-patch>.json`.
   O nome do arquivo em minúsculas, números e hífen.
3. Abra um pull request tocando só esse arquivo.

Um robô confere o formato e, passando, aprova e mergeia sozinho, sem revisão
humana. Reprovando, ele comenta no PR o motivo item por item; corrige e
empurra no mesmo PR.

O robô valida **forma**, não intenção. Patch malicioso bem-formado passa na
validação, é removido depois por banimento e quem já instalou vê o aviso no
app. Não publique patch que quebre o app dos outros.

O `catalog.json` é gerado pelo robô a partir dos patches publicados, não
edite ele na mão. O `banned.json` só o mantenedor edita.

## Formato do arquivo

Um patch por arquivo, sem envelope. Exemplo:

```json
{
  "name": "Random sempre 0",
  "description": "Força o retorno do gerador aleatório para 0. Unit desligada.",
  "targetPackage": "com.exemplo.app",
  "enabled": false,
  "publishedAt": "2026-12-27",
  "updatedAt": "2026-12-27",
  "patchVersion": "1.0",
  "units": [
    {
      "className": "java.util.Random",
      "methodName": "nextInt",
      "parameterTypes": ["int"],
      "returnType": "int",
      "enabled": false,
      "executeOriginal": true,
      "returnOverride": { "type": "int", "value": "0" },
      "argumentOverrides": {}
    }
  ]
}
```

Regras que o robô confere:

- Só a sua pasta: `patches/<seu-usuario>/`. Nada fora dela.
- Campos obrigatórios: `name`, `description`, `targetPackage`,
  `publishedAt`, `updatedAt`, `patchVersion` e `units` com pelo menos uma.
- Criador e identidade vêm do caminho: o app mostra seu usuário do GitHub e
  o selo Comunidade. Não declare `creator` divergente nem `origin` oficial,
  e o nome do patch não pode se passar por oficial.
- Tipos de valor suportados: `boolean`, `int`, `long`, `float`, `double`,
  `string` e `null` (null só pra tipo não primitivo). O valor vai como texto
  e precisa combinar com o tipo declarado do retorno ou do argumento.
- Sem unit duplicada pro mesmo método e sem unit ligada que não faz nada.
- Limites: arquivo até 64 KB, até 50 units, nome até 80 caracteres,
  descrição até 1000, valor string até 500.

## Atualizar um patch seu

Edite o mesmo arquivo num PR novo, subindo o `patchVersion` e o `updatedAt`.
O `publishedAt` não muda. Quem já instalou vê a atualização disponível no
app e atualiza na mão, nada é automático.

## Banimento

Patch que quebra app alheio ou age de má-fé sai da loja: o arquivo é apagado
e entra em `banned.json`. O download desativa e quem já instalou vê que não
está mais disponível na loja. O app não desliga nem apaga o patch de ninguém;
quem decide é o usuário, agora sabendo.
