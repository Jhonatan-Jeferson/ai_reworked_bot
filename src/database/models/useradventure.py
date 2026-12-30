"""Modelo de vínculo entre usuários e aventuras."""

from datetime import date as Date
from typing import ClassVar, Self
from uuid import UUID

import asyncpg


class UserAdventure:
    """Representa o vínculo entre um usuário e uma aventura.

    :ivar _pool: Pool PostgreSQL usado pelas operações do modelo.
    :ivar user_id: Identificador do usuário.
    :ivar adventure_id: UUID da aventura, ou ``None`` para um lançamento avulso.
    :ivar created_at: Data em que o vínculo foi criado.
    :ivar extra_progression: Progresso adicional registrado para o vínculo.
    :ivar description: Descrição do lançamento.
    """

    __table_name__: ClassVar[str] = "user_adventures"
    _pool: asyncpg.Pool
    user_id: str
    adventure_id: UUID | None
    created_at: Date | None
    extra_progression: int | None
    description: str | None

    def __init__(
        self,
        pool: asyncpg.Pool,
        user_id: str,
        adventure_id: UUID | None = None,
        created_at: Date | None = None,
        extra_progression: int | None = None,
        description: str | None = None,
    ) -> None:
        """Inicializa um lançamento associado a um pool PostgreSQL.

        :param pool: Pool usado pelas operações do modelo.
        :param user_id: Identificador do usuário.
        :param adventure_id: UUID da aventura, ou ``None`` para lançamento avulso.
        :param created_at: Data do vínculo; usa a data atual ao salvar se omitida.
        :param extra_progression: Progresso adicional registrado.
        :param description: Texto do lançamento.
        :type pool: asyncpg.Pool
        :type user_id: str
        :type adventure_id: UUID | None
        :type created_at: datetime.date | None
        :type extra_progression: int | None
        :type description: str | None
        :return: None
        :rtype: None
        """
        self._pool = pool
        self.user_id = user_id
        self.adventure_id = adventure_id
        self.created_at = created_at
        self.extra_progression = extra_progression
        self.description = description

    @classmethod
    async def get_by_user_id(
        cls, pool: asyncpg.Pool, user_id: str
    ) -> list[Self]:
        """Lista lançamentos de aventura e de progresso avulsos de um usuário.

        :param pool: Pool de conexões com o banco de dados.
        :param user_id: Identificador do usuário.
        :type pool: asyncpg.Pool
        :type user_id: str
        :return: Vínculos encontrados para o usuário.
        :rtype: list[Self]
        """
        rows: list[asyncpg.Record] = await pool.fetch(
            """
            SELECT user_id, adventure_id, created_at, extra_progression, description
            FROM user_adventures
            WHERE user_id = $1
            """,
            user_id,
        )
        return [
            cls(
                pool=pool,
                user_id=row["user_id"],
                adventure_id=row["adventure_id"],
                created_at=row["created_at"],
                extra_progression=row["extra_progression"],
                description=row["description"],
            )
            for row in rows
        ]

    @classmethod
    async def get_history_by_user_id(
        cls,
        pool: asyncpg.Pool,
        user_id: str,
        limit: int = 100,
    ) -> list[asyncpg.Record]:
        """Busca o histórico de PA, com ou sem aventura associada."""
        return await pool.fetch(
            """
            SELECT
                user_adventures.created_at,
                CASE
                    WHEN user_adventures.adventure_id IS NULL
                        THEN COALESCE(user_adventures.extra_progression, 0)
                    ELSE COALESCE(adventures.progression, 0)
                        + COALESCE(user_adventures.extra_progression, 0)
                END AS amount,
                COALESCE(
                    user_adventures.description,
                    'Aventura: ' || COALESCE(adventures.name, 'Sem título')
                ) AS description,
                user_adventures.adventure_id,
                adventures.name AS adventure_name
            FROM user_adventures
            LEFT JOIN adventures
                ON adventures.id = user_adventures.adventure_id
            WHERE user_adventures.user_id = $1
            ORDER BY
                user_adventures.created_at DESC,
                user_adventures.adventure_id DESC NULLS LAST,
                user_adventures.description ASC NULLS LAST,
                user_adventures.extra_progression DESC NULLS LAST
            LIMIT $2
            """,
            user_id,
            limit,
        )

    async def save(self) -> None:
        """Insere ou atualiza este lançamento no banco de dados.

        Atualiza ``created_at`` com a data persistida.

        :return: None
        :rtype: None
        :raises RuntimeError: Se a consulta não retornar a data persistida.
        :raises asyncpg.PostgresError: Se a operação falhar no banco de dados.
        """
        row: asyncpg.Record | None = await self._pool.fetchrow(
            """
            INSERT INTO user_adventures (
                user_id, adventure_id, created_at, extra_progression, description
            )
            VALUES ($1, $2, COALESCE($3, CURRENT_DATE), $4, $5)
            ON CONFLICT (user_id, adventure_id)
                WHERE adventure_id IS NOT NULL
            DO UPDATE SET
                created_at = EXCLUDED.created_at,
                adventure_id = EXCLUDED.adventure_id,
                extra_progression = EXCLUDED.extra_progression,
                description = EXCLUDED.description
            RETURNING created_at
            """,
            self.user_id,
            self.adventure_id,
            self.created_at,
            self.extra_progression,
            self.description,
        )
        if row is None:
            raise RuntimeError("Saving a user adventure did not return its date.")
        self.created_at = row["created_at"]
