"""Modelo de usuário e operações de persistência."""

from datetime import date as Date
from typing import ClassVar, Self

import asyncpg


class User:
    """Representa um usuário armazenado no banco de dados.

    :ivar _pool: Pool PostgreSQL usado pelas operações do modelo.
    :ivar id: Identificador externo do usuário.
    :ivar progress: Progresso atual do usuário.
    :ivar max_chars: Número máximo de personagens permitido.
    """

    __table_name__: ClassVar[str] = "users"
    _pool: asyncpg.Pool
    id: str
    progress: int
    max_chars: int

    def __init__(
        self,
        pool: asyncpg.Pool,
        id: str,
        progress: int = 0,
        max_chars: int = 1,
    ) -> None:
        """Inicializa um usuário associado a um pool PostgreSQL.

        :param pool: Pool usado pelas operações do modelo.
        :param id: Identificador externo do usuário.
        :param progress: Progresso inicial do usuário.
        :param max_chars: Limite inicial de personagens.
        :type pool: asyncpg.Pool
        :type id: str
        :type progress: int
        :type max_chars: int
        :return: None
        :rtype: None
        """
        self._pool = pool
        self.id = id
        self.progress = progress
        self.max_chars = max_chars

    @classmethod
    async def get_by_id(
        cls, pool: asyncpg.Pool, user_id: str
    ) -> Self:
        """Busca um usuário pelo identificador ou cria e retorna um novo.

        :param pool: Pool de conexões com o banco de dados.
        :param user_id: Identificador do usuário a buscar.
        :type pool: asyncpg.Pool
        :type user_id: str
        :return: Usuário encontrado ou criado.
        :rtype: Self
        :raises RuntimeError: Se o usuário não puder ser encontrado após a criação.
        """
        row: asyncpg.Record | None = await pool.fetchrow(
            "SELECT id, progress, max_chars FROM users WHERE id = $1",
            user_id,
        )
        if row is None:
            row = await pool.fetchrow(
                """
                INSERT INTO users (id)
                VALUES ($1)
                ON CONFLICT (id) DO NOTHING
                RETURNING id, progress, max_chars
                """,
                user_id,
            )
        if row is None:
            row = await pool.fetchrow(
                "SELECT id, progress, max_chars FROM users WHERE id = $1",
                user_id,
            )
        if row is None:
            raise RuntimeError("The user was not found after attempting to create it.")
        return cls(
            pool=pool,
            id=row["id"],
            progress=row["progress"],
            max_chars=row["max_chars"],
        )

    async def save(self) -> None:
        """Insere ou atualiza este usuário no banco de dados.

        :return: None
        :rtype: None
        :raises asyncpg.PostgresError: Se a operação falhar no banco de dados.
        """
        await self._pool.execute(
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

    async def add_progress(
        self,
        amount: int,
        description: str,
        created_at: Date | None = None,
        record: bool = True,
    ) -> int | None:
        """Aplica PA e registra um lançamento avulso quando solicitado."""
        async with self._pool.acquire() as connection:
            return await self._add_progress_on_connection(
                connection,
                amount,
                description,
                created_at,
                record,
            )

    async def _add_progress_on_connection(
        self,
        connection: asyncpg.pool.PoolConnectionProxy,
        amount: int,
        description: str,
        created_at: Date | None = None,
        record: bool = True,
    ) -> int | None:
        """Aplica PA usando uma conexão já adquirida, inclusive em transações."""
        row: asyncpg.Record | None = await connection.fetchrow(
            """
            WITH updated_user AS (
                UPDATE users
                SET progress = (progress::bigint + $2)::integer
                WHERE id = $1
                  AND progress::bigint + $2 BETWEEN 0 AND 2147483647
                RETURNING id, progress
            ),
            recorded_change AS (
                INSERT INTO user_adventures (
                    user_id, adventure_id, extra_progression, description, created_at
                )
                SELECT id, NULL, $2, $3, COALESCE($4, CURRENT_DATE)
                FROM updated_user
                WHERE $5
                RETURNING user_id
            )
            SELECT updated_user.progress
            FROM updated_user
            WHERE NOT $5
               OR EXISTS (
                    SELECT 1
                    FROM recorded_change
                    WHERE recorded_change.user_id = updated_user.id
               )
            """,
            self.id,
            amount,
            description,
            created_at,
            record,
        )
        return row["progress"] if row is not None else None
