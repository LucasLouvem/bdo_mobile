# Entrega com TDD

1. Crie a branch a partir da main atualizada. O Tester escreve o teste de regressão ou do comportamento esperado e confirma que falha pelo motivo esperado (Red).
2. O Dev implementa o mínimo para passar (Green). Refatora e repete a suíte. O CTO registra na PR a evidência das duas execuções com o contexto da mudança.
3. Teste a interface no navegador antes de compartilhar o QR do Expo Go. Não inicie emuladores.
4. Abra PR para main. Aguarde test, security e secrets e confira o Preview antes do merge.

## Proteção local

Com Python 3, Bash e Gitleaks 8.30.1 disponíveis, execute `git config --local core.hooksPath .githooks` no clone após integrar esta branch. O hook inspeciona o conteúdo preparado para commit. Para verificar o histórico no Linux x64, use `bash ci/gitleaks.sh --log-opts=HEAD`.

Use variáveis de ambiente para configuração. Credenciais ficam no servidor, em variáveis sensíveis separadas por ambiente. Tudo que começa com EXPO_PUBLIC_ é público. Use somente nomes e valores vazios em .env.example. Nunca versione chaves, arquivos .env ou credenciais literais. Se houver exposição, revogue e substitua a credencial antes de limpar o histórico.

Mantenha o lockfile do npm e inclua todas as dependências da API no conjunto auditado por requirements-dev.txt. Corrija alertas antes de integrar. O CI exige npm test no mobile e contratos HTTP na API.
