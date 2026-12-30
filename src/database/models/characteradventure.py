"""Modelo de vínculo entre personagens e aventuras."""

from datetime import date as Date
from typing import ClassVar, Self
from uuid import UUID

import asyncpg

from .user import User


class _DuplicateParticipationError(Exception):
    """Força o rollback quando a conta já participa da aventura."""


class CharacterAdventure:
    """Representa o vínculo entre um personagem e uma aventura.

    :ivar _pool: Pool PostgreSQL usado pelas operações do modelo.
    :ivar char_id: UUID do personagem.
    :ivar adventure_id: UUID da aventura, ou ``None`` para um lançamento avulso.
    :ivar created_at: Data em que o vínculo foi criado.
    :ivar extra_xp: Experiência adicional registrada para o vínculo.
    :ivar description: Descrição do lançamento.
    """

    __table_name__: ClassVar[str] = "character_adventures"
    _pool: asyncpg.Pool
    char_id: UUID
    adventure_id: UUID | None
    created_at: Date | None
    extra_xp: int | None
    description: str | None

    def __init__(
        self,
        pool: asyncpg.Pool,
        char_id: UUID,
        adventure_id: UUID | None = None,
        created_at: Date | None = None,
        extra_xp: int | None = None,
        description: str | None = None,
    ) -> None:
        """Inicializa um lançamento associado a um pool PostgreSQL.

        :param pool: Pool usado pelas operações do modelo.
        :param char_id: UUID do personagem.
        :param adventure_id: UUID da aventura, ou ``None`` para lançamento avulso.
        :param created_at: Data do vínculo; usa a data atual ao salvar se omitida.
        :param extra_xp: Experiência adicional registrada.
        :param description: Texto do lançamento.
        :type pool: asyncpg.Pool
        :type char_id: UUID
        :type adventure_id: UUID | None
        :type created_at: datetime.date | None
        :type extra_xp: int | None
        :type description: str | None
        :return: None
        :rtype: None
        """
        self._pool = pool
        self.char_id = char_id
        self.adventure_id = adventure_id
        self.created_at = created_at
        self.extra_xp = extra_xp
        self.description = description

    @classmethod
    async def get_by_char_id(
        cls, pool: asyncpg.Pool, char_id: UUID
    ) -> list[Self]:
        """Lista lançamentos de aventura e de XP avulsos de um personagem.

        :param pool: Pool de conexões com o banco de dados.
        :param char_id: UUID do personagem.
        :type pool: asyncpg.Pool
        :type char_id: UUID
        :return: Vínculos encontrados para o personagem.
        :rtype: list[Self]
        """
        rows: list[asyncpg.Record] = await pool.fetch(
            """
            SELECT char_id, adventure_id, created_at, extra_xp, description
            FROM character_adventures
            WHERE char_id = $1
            """,
            char_id,
        )
        return [
            cls(
                pool=pool,
                char_id=row["char_id"],
                adventure_id=row["adventure_id"],
                created_at=row["created_at"],
                extra_xp=row["extra_xp"],
                description=row["description"],
            )
            for row in rows
        ]

    @classmethod
    async def get_history_by_char_id(
        cls,
        pool: asyncpg.Pool,
        char_id: UUID,
        limit: int = 100,
    ) -> list[asyncpg.Record]:
        """Busca as aventuras e XP registrados no histórico de um personagem."""
        return await pool.fetch(
            """
            SELECT
                character_adventures.adventure_id,
                character_adventures.created_at,
                character_adventures.extra_xp,
                character_adventures.description AS entry_description,
                adventures.name,
                adventures.description AS adventure_description,
                adventures."type" AS adventure_type,
                adventures.date AS adventure_date,
                adventures.master_id,
                adventures.xp AS base_xp,
                CASE
                    WHEN character_adventures.adventure_id IS NULL
                        THEN COALESCE(character_adventures.extra_xp, 0)
                    ELSE COALESCE(adventures.xp, 0)
                        + COALESCE(character_adventures.extra_xp, 0)
                END AS awarded_xp
            FROM character_adventures
            LEFT JOIN adventures
                ON adventures.id = character_adventures.adventure_id
            WHERE character_adventures.char_id = $1
            ORDER BY
                COALESCE(adventures.date, character_adventures.created_at) DESC,
                character_adventures.created_at DESC,
                character_adventures.adventure_id DESC NULLS LAST,
                character_adventures.description ASC NULLS LAST,
                character_adventures.extra_xp DESC NULLS LAST
            LIMIT $2
            """,
            char_id,
            limit,
        )

    @classmethod
    async def register_participation(
        cls,
        pool: asyncpg.Pool,
        char_id: UUID,
        user_id: str,
        adventure_id: UUID,
        xp_award: int,
        progression_award: int,
        extra_xp: int,
        extra_progression: int,
        progression_description: str,
    ) -> bool:
        """Registra participação e recompensas em uma operação atômica."""
        try:
            async with pool.acquire() as connection:
                async with connection.transaction():
                    character: asyncpg.Record | None = await connection.fetchrow(
                        """
                        UPDATE characters
                        SET xp = (xp::bigint + $3)::integer
                        WHERE id = $1
                          AND owner = $2
                          AND xp::bigint + $3 BETWEEN 0 AND 2147483647
                        RETURNING id
                        """,
                        char_id,
                        user_id,
                        xp_award,
                    )
                    if character is None:
                        return False

                    user_adventure: asyncpg.Record | None = await connection.fetchrow(
                        """
                        INSERT INTO user_adventures (
                            user_id, adventure_id, extra_progression, description
                        )
                        VALUES ($1, $2, $3, $4)
                        ON CONFLICT (user_id, adventure_id)
                            WHERE adventure_id IS NOT NULL
                        DO NOTHING
                        RETURNING user_id
                        """,
                        user_id,
                        adventure_id,
                        extra_progression,
                        progression_description,
                    )
                    if user_adventure is None:
                        raise _DuplicateParticipationError

                    character_adventure: asyncpg.Record | None = await connection.fetchrow(
                        """
                        INSERT INTO character_adventures (
                            char_id, adventure_id, extra_xp
                        )
                        VALUES ($1, $2, $3)
                        ON CONFLICT (char_id, adventure_id)
                            WHERE adventure_id IS NOT NULL
                        DO NOTHING
                        RETURNING char_id
                        """,
                        char_id,
                        adventure_id,
                        extra_xp,
                    )
                    if character_adventure is None:
                        raise _DuplicateParticipationError

                    user = User(pool=pool, id=user_id)
                    updated_progress = await user._add_progress_on_connection(
                        connection,
                        progression_award,
                        progression_description,
                        record=False,
                    )
                    if updated_progress is None:
                        raise RuntimeError(
                            "Registering an adventure did not update user progress."
                        )
        except _DuplicateParticipationError:
            return False
        return True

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
            INSERT INTO character_adventures (
                char_id, adventure_id, created_at, extra_xp, description
            )
            VALUES ($1, $2, COALESCE($3, CURRENT_DATE), $4, $5)
            ON CONFLICT (char_id, adventure_id)
                WHERE adventure_id IS NOT NULL
            DO UPDATE SET
                created_at = EXCLUDED.created_at,
                adventure_id = EXCLUDED.adventure_id,
                extra_xp = EXCLUDED.extra_xp,
                description = EXCLUDED.description
            RETURNING created_at
            """,
            self.char_id,
            self.adventure_id,
            self.created_at,
            self.extra_xp,
            self.description,
        )
        if row is None:
            raise RuntimeError("Saving a character adventure did not return its date.")
        self.created_at = row["created_at"]
