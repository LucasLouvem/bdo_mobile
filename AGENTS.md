# Guia BDO

Ao iniciar, retomar após compactação ou trocar de tarefa, leia mega-brain/README.md e os registros de cada função, se existirem. Confira o estado real dos arquivos e do Git. Se faltar a memória local, recupere o contexto com o CTO e registre as lacunas. Nunca publique a memória ou grave segredos nela.

Escolha a skill pela função atribuída no Orca. Na ausência de atribuição, coordene como CTO.
- CTO e SecOps usam .agents/skills/bdo-cto/SKILL.md
- Dev Claude usa .claude/skills/bdo-dev/SKILL.md
- Tester Codex usa .agents/skills/bdo-tester/SKILL.md

## Entrega

1. O CTO coordena a branch por tarefa. Verifique alterações locais e faça git fetch origin. Crie a branch a partir de origin/main atualizada antes de implementar. Sem main ou remoto, preserve o trabalho local e aguarde o repositório. Nunca descarte alterações para trocar de branch.
2. Dev e QA trabalham na branch acordada. Em diretório compartilhado, só o CTO troca a branch. Revise o diff, adicione arquivos explicitamente e confira o staged. Separe mudanças por finalidade. Nunca inclua segredos, mega-brain, dependências ou arquivos alheios.
3. Use Conventional Commits em uma linha, somente título, sem corpo, trailers ou coautoria. Exemplo `feat(api): consulta preços do mercado SA`. Use título convencional também na PR.
4. Trabalhe localmente até pedido explícito do usuário para subir. Isso vale para push, abertura e atualização de PR. Quando autorizado, envie apenas a branch da tarefa e abra PR para main com .github/pull_request_template.md. Descreva o anterior com base no código da main, o atual pelo diff da PR e a motivação pelo problema e solução. Se for a primeira entrega, indique o que ainda não existia.
5. Confira o Preview automático da Vercel na PR e os testes antes do merge. Não use push direto para main, force push, deploy manual ou credenciais de produção em preview. O merge na main aciona a produção pela integração da Vercel. Não faça merge sem autorização do responsável.

## Escopo do produto

Consulta pública em PT-BR, sem cadastro, login, perfil ou escrita de dados de jogadores. Não implementar inventário editável, favoritos persistentes ou metas neste escopo. A API de consulta deve funcionar sem autenticação do jogador.
