# Entrega com TDD

1. Crie a branch a partir da main atualizada. O Tester indica apenas o que cobrir. O Dev escreve o teste de regressão ou do comportamento esperado e confirma que falha pelo motivo esperado (Red).
2. O Dev implementa o mínimo para passar (Green). Refatora e repete a suíte. O CTO registra na PR a evidência das duas execuções com o contexto da mudança.
3. Teste a interface no navegador antes de compartilhar o QR do Expo Go. Não inicie emuladores.
4. Somente quando o responsável pedir para subir, envie a branch e abra ou atualize a PR para main. Aguarde test, security e secrets e confira o Preview antes do merge.

## Proteção local

Com Python 3, Bash e Gitleaks 8.30.1 disponíveis, execute `git config --local core.hooksPath .githooks` no clone após integrar esta branch. O hook inspeciona o conteúdo preparado para commit. Para verificar o histórico no Linux x64, use `bash ci/gitleaks.sh --log-opts=HEAD`.

Use variáveis de ambiente para configuração. Credenciais ficam no servidor, em variáveis sensíveis separadas por ambiente. Tudo que começa com EXPO_PUBLIC_ é público. Use somente nomes e valores vazios em .env.example. Nunca versione chaves, arquivos .env ou credenciais literais. Se houver exposição, revogue e substitua a credencial antes de limpar o histórico.

Mantenha o lockfile do npm e inclua todas as dependências da API no conjunto auditado por requirements-dev.txt. Corrija alertas antes de integrar. O CI exige npm test no mobile e contratos HTTP na API.

## Comandos

Rode na raiz do projeto. `npm run` sem argumentos lista todos.

| Comando | O que faz |
|---|---|
| `npm run setup` | Instala as dependências da API e do app e cria o `.env` a partir do modelo |
| `npm run up` e `npm run down` | Liga e desliga o banco local, mantendo os dados |
| `npm run dev` | Liga o banco, a API e o Expo com o endereço da rede local |
| `npm run dev:api` e `npm run dev:app` | Sobe só a API ou só o app |
| `npm run db:migrate` | Aplica no banco local as migrações de `db/migrations` que faltam. Pode ser repetido |
| `npm run db:psql` e `npm run db:logs` | Abre o banco de desenvolvimento ou mostra os logs |
| `npm run lint` e `npm run lint:fix` | Verifica ou corrige o estilo, com checagem de tipos no primeiro |
| `npm test` | Testes da API e do app, com as fontes simuladas. Falha se algo tentar acessar a rede |
| `npm run test:live` | Contrato de preços contra a Arsha real, com duas consultas. Só quando for necessário |
| `npm run check` | Lint, tipos e testes em paralelo |
| `npm run security` | Auditoria de dependências e do código Python |
| `npm run secrets` | Procura credenciais no histórico do Git |

`API_PORT=8010 APP_PORT=8091 npm run dev` usa outras portas. Os scripts `legacy:*` são do protótipo Vite.
