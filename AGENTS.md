# AGENTS.md

Este repositório contém o bot de Discord MidgardRPG em fase de rework. Leia este arquivo antes de pesquisar ou alterar o código.

## Visão rápida

- O projeto é Python 3.14+ e usa `uv`, `discord.py`/`AutoShardedBot` e PostgreSQL via `asyncpg`.
- Não parta do `reference/` como fonte principal: ele contém código legado e pode não existir em um clone ou checkout. Consulte-o somente quando precisar comparar comportamento antigo ou recuperação de uma regra.
- A documentação executável atual começa no código de `src/` e no schema em `src/database/scripts/structure.sql`.
- Prefira SQL parametrizado e operações assíncronas.
- Não adicione, edite ou divulgue credenciais. `.env`, certificados TLS e diretórios gerados já estão ignorados pelo Git.

## Onde procurar

- `README.md`: visão geral do produto, funcionalidades atuais e comandos básicos de instalação.
- `pyproject.toml` e `uv.lock`: versão de Python, dependências e ambiente gerenciado pelo `uv`.
- `src/main.py`: ponto de entrada; carrega `.env` quando `python-dotenv` está disponível e inicia `Bot`.
- `src/core/bot.py`: classe do bot, intents, setup_hook e carregamento dinâmico das extensões em `src/commands/`.
- `src/core/help_command.py`: comando de ajuda personalizado.
- `src/core/logger.py`: criação dos loggers usados pelos módulos.
- `src/commands/<grupo>/`: implementação dos comandos, Cogs e interfaces Discord.
- `src/commands/<grupo>/__init__.py`: contrato `setup(client)` que registra os Cogs de cada extensão.
- `src/commands/fichas/`: criação, consulta, edição, exclusão, XP, PA, banco e painéis de personagens.
- `src/commands/fichas/ui/`: Components V2, modais, selects e confirmações de fichas.
- `src/commands/aventuras/`: publicação de aventuras, recompensas e participação.
- `src/commands/aventuras/ui/`: interface dos botões Joguei/Mestrei e seleção de ficha.
- `src/commands/dices/`: detecção de expressões em mensagens e execução das rolagens.
- `src/tasks/<módulo>/`: tasks do bot executadas como tasks do `discord.py`, organizadas em módulos plugin da mesma forma que os comandos.
- `src/database/connection.py`: conexão assíncrona PostgreSQL e contexto TLS.
- `src/database/models/`: modelos, consultas e operações de persistência por tabela.
- `src/database/models/__init__.py`: exportações públicas dos modelos.
- `src/database/scripts/structure.sql`: definição e alterações DDL das tabelas.
- `reference/`: coleção opcional de projetos/bots antigos (`Rog/` e `krig/`). Ela pode estar ausente. Nunca importe código de `reference/` no runtime atual; use apenas como referência histórica.

## Arquitetura e fluxo

1. `src/main.py` cria `core.Bot`.
2. `Bot.setup_hook()` lista `src/commands/` e chama `load_extension` para cada subgrupo.
3. Cada `src/commands/<grupo>/__init__.py` cria e registra um pool PostgreSQL de até uma conexão, aberta sob demanda, para os Cogs.
4. Cogs em `cog.py` expõem comandos híbridos/slash e conectam ações às interfaces em `ui/`.
5. Interfaces usam os modelos em `src/database/models/` para ler ou alterar o PostgreSQL.
6. `on_ready()` sincroniza os slash commands no Discord.

Tasks periódicas ou em segundo plano do bot serão implementadas como tasks do `discord.py` dentro de módulos plugin em `src/tasks/<módulo>/`, seguindo a organização modular dos comandos. Cada módulo deve encapsular sua task e seu registro de plugin, sem depender de código legado em `reference/`.

## Banco de dados

Use `src/database/scripts/structure.sql` como fonte do schema e os modelos como convenção das consultas atuais.

Tabelas principais:

- `users`: usuário Discord, PA geral (`progress`) e limite de personagens (`max_chars`);
- `characters`: ficha, proprietário, classe, espécie, imagem, XP e saldo textual;
- `adventures`: aventura, tipo, mestre, XP, PA, recompensas e data;
- `character_adventures`: vínculos e históricos de XP por ficha;
- `user_adventures`: vínculos e históricos de PA por conta;
- `bank_transactions`: extrato bancário em peças de cobre.

Particularidades importantes:

- IDs Discord são armazenados como `TEXT`.
- IDs de personagens e aventuras são UUID.
- A posição das fichas em comandos diretos é 1-based, ordenada por `created_at` e `id`.
- O saldo aceita cobre inteiro ou uma string com `pp`, `gp`, `sp` e `cp`; use `src/commands/fichas/bank.py` para converter/formatar.
- XP, PA e dinheiro usam limites e/ou verificações condicionais para evitar resultados inválidos.
- Ajustes avulsos devem ser registrados com `adventure_id = NULL` em `character_adventures` ou `user_adventures`.

## Convenções de alteração

- Preserve as interfaces Discord: híbridos (`hybrid_command`) podem funcionar como prefixo e slash; respostas críticas podem ser efêmeras.
- Valide entrada nos Cogs antes de chamar modelos; confirme propriedade do personagem antes de editar/excluir/sacar.
- Em operações de participação ou recompensa, use a operação atômica já existente em `CharacterAdventure.register_participation()` em vez de criar fluxos paralelos com várias consultas.
- Para saldo bancário, use `Character.update_money()`; ele atualiza o personagem e cria o `bank_transaction` na mesma operação.
- Para XP e PA avulsos, use `Character.update_xp()` e `User.add_progress()`; eles registram lançamentos retroativos quando aplicável.
- Não introduza um ORM novo nem substitua `asyncpg` em alterações pontuais.
- Não use casts ou workarounds `as any` equivalentes em Python.
- Preserve nomes existentes em português nas mensagens de usuário e nos valores de banco usados pelo projeto (`deposito`, `saque`, `missao`, `cacada`).
- Atualize `structure.sql` quando uma alteração exigir mudança de schema e atualize o modelo correspondente.
- Atualize `README.md` quando o comportamento público ou o modo de execução mudar.

## Configuração local

O perfil do PowerShell deste ambiente configura o `uv` para criar o ambiente virtual e instalar dependências em uma pasta separada do repositório. Ao executar `uv` pelo PowerShell, use essa configuração: 
```
function uv {
    $folderName = Split-Path $pwd -Leaf
    $folderPath = "C:\python_envs\$folderName"
    $env:UV_PROJECT_ENVIRONMENT = $folderPath
    $uvExe = (Get-Command uv -CommandType Application).Source
    & $uvExe @args
}
```

Variáveis esperadas pela implementação atual:

- `DISCORD_BOT_TOKEN`
- `DATABASE_HOST`
- `DATABASE_PORT`
- `DATABASE_NAME`
- `DATABASE_USER`
- `DATABASE_PASSWORD`

Um `.env` local pode fornecer essas variáveis. O certificado TLS é procurado em `src/database/certs/certificate.pem` pelo caminho relativo à raiz do processo; execute a partir da raiz do repositório.

## Pesquisa eficiente

- Para um comando Discord, comece pelo grupo em `src/commands/<grupo>/cog.py` e depois siga para `ui/` ou modelos.
- Para um campo ou registro do banco, procure primeiro o nome da tabela em `src/database/scripts/structure.sql` e depois em `src/database/models/`.
- Para histórico de aventura/XP/PA ou extrato, procure em `character_manager.py`, `characteradventure.py`, `useradventure.py` e `bank_transaction.py`.
- Para comportamento legado, verifique `reference/` somente se o diretório existir. Não o trate como parte obrigatória nem copie dependências antigas para o bot atual.
