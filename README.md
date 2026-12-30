# ⚔️ Bot MidgardRPG

O **Bot MidgardRPG** é um bot para Discord desenvolvido sob medida para a comunidade e as mesas de RPG de Midgard. Seu propósito é centralizar e automatizar a gestão de fichas de personagens, histórico de aventuras, distribuição de recompensas, economia/banco e utilidades para mestres e jogadores durante as sessões.

---

## 📌 Sobre o Projeto e Estado Atual

O projeto encontra-se atualmente em uma fase de **reestruturação arquitetural (rework)**, com foco em modernização, escalabilidade e robustez. Toda a base de código foi replanejada para operar de forma totalmente assíncrona e desacoplada, utilizando as melhores práticas do ecossistema Python moderno.

### O que o projeto contempla atualmente:

- 👤 **Gestão de Usuários e Jogadores:**
  - Controle de progresso individual de cada participante na comunidade.

- 📜 **Fichas e Personagens:**
  - Cadastro completo de personagens com nome, classe, espécie, imagem/avatar, experiência (XP) acumulada e inventário financeiro/moedas.
  - Modelagem relacional e persistente, permitindo que cada jogador gerencie seus próprios personagens.
  - Comandos diretos: `/fichas criar`, `/fichas depositar`, `/fichas sacar`, `/fichas excluir` e `/fichas imagem`.
  - Painel de gerenciamento: `/fichas gerenciar`, com histórico de aventuras, extrato bancário paginado e lançamentos de PA com descrição e data retroativa.
  - Ajustes avulsos de PA e XP também aparecem nos históricos correspondentes, mesmo sem vínculo com uma aventura.
  - Consulta administrativa: `/fichas consultar`, para visualizar perfil, fichas, históricos e extrato de outro membro e registrar ajustes retroativos de PA.
  - Nos comandos diretos, informe o número da ficha na ordem exibida no painel, começando em 1.

- 🗺️ **Sistema de Aventuras e Sessões:**
  - Registro de aventuras com data, nível de progressão, pontos de experiência e recompensas.
  - Vínculo n:n entre usuários/personagens e aventuras participadas (`user_adventures` e `character_adventures`), rastreando histórico e bonificações extras de XP e progresso.
  - O comando `/recompensa` publica uma aventura; os botões **Joguei** e **Mestrei** registram a ficha no histórico e aplicam XP e PA.

- 🎲 **Módulos de Mesa e Dados:**
  - Estrutura modular para comandos de rolagem de dados (`dices`), progressão de fichas e sistema bancário/econômico.

---

## 🛠️ Tecnologias Utilizadas

- **Linguagem:** [Python 3.14+](https://www.python.org/)
- **Framework Discord:** [discord.py 2.7+](https://discordpy.readthedocs.io/) com suporte a `AutoShardedBot`, comandos de barra (*Slash Commands*) e prefixo
- **Banco de Dados:** [PostgreSQL](https://www.postgresql.org/) com conexão assíncrona de alto desempenho via [asyncpg](https://magicstack.github.io/asyncpg/) e autenticação segura via TLS/SSL
- **Gerenciador de Pacotes e Ambientes:** [uv](https://docs.astral.sh/uv/)

---

## 📂 Estrutura do Projeto

```text
ai_reworked_bot/
├── src/
│   ├── commands/             # Extensões e comandos modulares (Cogs)
│   │   ├── aventuras/        # Comandos de aventuras e recompensas
│   │   ├── dices/            # Rolagens de dados e mecânicas de RPG
│   │   └── fichas/           # Gestão de fichas, banco e progresso
│   ├── core/                 # Inicialização e núcleo do bot
│   │   ├── bot.py            # Instância AutoShardedBot e carregamento dinâmico
│   │   ├── help_command.py   # Sistema customizado de ajuda (Embeds)
│   │   └── logger.py         # Configuração de logging estruturado
│   ├── database/             # Camada de dados e persistência
│   │   ├── certs/            # Certificados TLS para conexão segura
│   │   ├── models/           # Modelos de dados (User, Character, Adventure, etc.)
│   │   ├── connection.py     # Gerenciamento de conexão com PostgreSQL
│   │   └── structure.sql     # DDL e schema do banco de dados
│   └── main.py               # Ponto de entrada da aplicação
├── pyproject.toml            # Metadados e dependências do projeto
├── uv.lock                   # Trava de dependências (uv)
└── README.md                 # Apresentação e documentação do projeto
```

---

## 🚀 Como Executar

### Pré-requisitos
- Python 3.14+
- Gerenciador [uv](https://docs.astral.sh/uv/) instalado
- Instância PostgreSQL configurada

### Passo a passo

1. **Clone o repositório e instale as dependências:**
   ```bash
   uv sync
   ```

2. **Configure as variáveis de ambiente:**
   Crie um arquivo `.env` na raiz do projeto com as seguintes chaves:
   ```env
   DISCORD_BOT_TOKEN="seu_token_do_bot"
   DATABASE_HOST="seu_host_postgresql"
   DATABASE_PORT=5432
   DATABASE_NAME="seu_banco"
   DATABASE_PASSWORD="sua_senha"
   ```

3. **Inicie o bot:**
   ```bash
   uv run python src/main.py
   ```
