"""Modelo de usuário e operações de persistência."""

from typing import ClassVar, Self

import asyncpg


class User:
    """Representa um usuário armazenado no banco de dados.

    :ivar _connection: Conexão compartilhada usada pelas operações do modelo.
    :ivar id: Identificador externo do usuário.
    :ivar progress: Progresso atual do usuário.
    :ivar max_chars: Número máximo de personagens permitido.
    """

    __table_name__: ClassVar[str] = "users"
    _connection: asyncpg.Connection
    id: str
    progress: int
    max_chars: int

    def __init__(
        self,
        connection: asyncpg.Connection,
        id: str,
        progress: int = 0,
        max_chars: int = 1,
    ) -> None:
        """Inicializa um usuário associado a uma conexão existente.

        :param connection: Conexão ativa a ser reutilizada pelo modelo.
        :param id: Identificador externo do usuário.
        :param progress: Progresso inicial do usuário.
        :param max_chars: Limite inicial de personagens.
        :type connection: asyncpg.Connection
        :type id: str
        :type progress: int
        :type max_chars: int
        :return: None
        :rtype: None
        """
        self._connection = connection
        self.id = id
        self.progress = progress
        self.max_chars = max_chars

    @classmethod
    async def get_by_id(
        cls, connection: asyncpg.Connection, user_id: str
    ) -> Self | None:
        """Busca um usuário pelo identificador.

        :param connection: Conexão ativa com o banco de dados.
        :param user_id: Identificador do usuário a buscar.
        :type connection: asyncpg.Connection
        :type user_id: str
        :return: Usuário encontrado ou ``None`` se não existir.
        :rtype: Self | None
        """
        row: asyncpg.Record | None = await connection.fetchrow(
            "SELECT id, progress, max_chars FROM users WHERE id = $1",
            user_id,
        )
        return (
            cls(
                connection=connection,
                id=row["id"],
                progress=row["progress"],
                max_chars=row["max_chars"],
            )
            if row
            else None
        )

    async def save(self) -> None:
        """Insere ou atualiza este usuário no banco de dados.

        :return: None
        :rtype: None
        :raises asyncpg.PostgresError: Se a operação falhar no banco de dados.
        """
        await self._connection.execute(
            """
            INSERT INTO users (id, progress, max_chars)
            VALUES ($1, $2, $3)
            ON CONFLICT (id) DO UPDATE
            SET progress = EXCLUDED.progress,
                max_chars = EXCLUDED.max_chars
            """,
            self.id,
            self.progress,
            self.max_chars,
        )
