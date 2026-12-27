# Patches da comunidade do Elastik

Publique seu patch do Elastik e compartilhe com a comunidade.
Cada patch publicado aqui aparece na loja do app, depois dos oficiais.

## Como publicar

1. Faça um fork deste repositório.
2. Crie um arquivo em `patches/<seu-usuario>/<nome-do-patch>.json`,
   com o nome em minúsculas, números e hífen.
3. Abra um pull request tocando só esse arquivo.

A validação automática confere o arquivo e, estando tudo certo, o patch
é publicado na loja. Se algo estiver fora do formato, o motivo aparece
no pull request: corrija e envie de novo no mesmo pull request.

## Exemplo

Um patch por arquivo, neste formato:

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

- `name` e `description`: o que aparece na loja. Descreva o que o patch
  faz de verdade.
- `targetPackage`: pacote do aplicativo que o patch modifica.
- `enabled`: o patch sempre entra desligado no aparelho de quem instala.
- `publishedAt` e `updatedAt`: datas de publicação e da última alteração,
  no formato `AAAA-MM-DD`.
- `patchVersion`: versão do patch, sobe a cada atualização.
- `units`: os métodos modificados. Cada unit diz a classe, o método, os
  tipos dos parâmetros e do retorno, e o que muda: retorno forçado em
  `returnOverride`, argumentos forçados em `argumentOverrides`.
  `executeOriginal` diz se o método original roda antes de o retorno ser
  trocado.

Quem instala vê as units no detalhe do patch antes de ligar, e o acesso
ao aplicativo alvo só é pedido quando o patch é ligado.

## Regras

- Um arquivo por patch, sempre na sua pasta: `patches/<seu-usuario>/`.
  Nada fora dela.
- O criador exibido na loja é o seu usuário do GitHub, tirado do caminho
  do arquivo. Não declare outro criador, e o nome do patch não pode se
  passar por oficial.
- Tipos de valor aceitos: `boolean`, `int`, `long`, `float`, `double`,
  `string` e `null` (null só para tipo não primitivo). O valor vai como
  texto e precisa combinar com o tipo declarado.
- Sem unit duplicada para o mesmo método e sem unit ligada que não faz
  nada.
- Limites: arquivo até 64 KB, até 50 units, nome até 80 caracteres,
  descrição até 1000, valor string até 500.

## Atualizar um patch seu

Edite o mesmo arquivo em um pull request novo, subindo o `patchVersion`
e o `updatedAt`. O `publishedAt` não muda. Quem já instalou vê a
atualização disponível no app e atualiza quando quiser.

## Remoção

Patch que quebra o aplicativo dos outros ou age de má-fé sai da loja:
o download é desativado e quem já instalou é avisado de que ele não
está mais disponível. O patch instalado não é desligado nem apagado;
quem decide é o usuário.

A validação confere o formato, não a intenção. Por isso a descrição
precisa ser honesta e as units ficam visíveis no detalhe antes de
instalar: quem instala confere o que o patch faz.

## Arquivos gerados

O `catalog.json` é gerado automaticamente a partir dos patches
publicados, não edite. O `banned.json` só o mantenedor edita.
