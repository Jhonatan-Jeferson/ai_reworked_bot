"""Modelo de vínculo entre personagens e aventuras."""

from datetime import date as Date
from typing import ClassVar, Self
from uuid import UUID

import asyncpg


class CharacterAdventure:
    """Representa o vínculo entre um personagem e uma aventura.

    :ivar _connection: Conexão compartilhada usada pelas operações do modelo.
    :ivar char_id: UUID do personagem.
    :ivar adventure_id: UUID da aventura.
    :ivar created_at: Data em que o vínculo foi criado.
    :ivar extra_xp: Experiência adicional registrada para o vínculo.
    """

    __table_name__: ClassVar[str] = "character_adventures"
    _connection: asyncpg.Connection
    char_id: UUID
    adventure_id: UUID
    created_at: Date | None
    extra_xp: int | None

    def __init__(
        self,
        connection: asyncpg.Connection,
        char_id: UUID,
        adventure_id: UUID,
        created_at: Date | None = None,
        extra_xp: int | None = None,
    ) -> None:
        """Inicializa o vínculo associado a uma conexão existente.

        :param connection: Conexão ativa a ser reutilizada pelo modelo.
        :param char_id: UUID do personagem.
        :param adventure_id: UUID da aventura.
        :param created_at: Data do vínculo; usa a data atual ao salvar se omitida.
        :param extra_xp: Experiência adicional registrada.
        :type connection: asyncpg.Connection
        :type char_id: UUID
        :type adventure_id: UUID
        :type created_at: datetime.date | None
        :type extra_xp: int | None
        :return: None
        :rtype: None
        """
        self._connection = connection
        self.char_id = char_id
        self.adventure_id = adventure_id
        self.created_at = created_at
        self.extra_xp = extra_xp

    @classmethod
    async def get_by_char_id(
        cls, connection: asyncpg.Connection, char_id: UUID
    ) -> list[Self]:
        """Lista os vínculos de aventura de um personagem.

        :param connection: Conexão ativa com o banco de dados.
        :param char_id: UUID do personagem.
        :type connection: asyncpg.Connection
        :type char_id: UUID
        :return: Vínculos encontrados para o personagem.
        :rtype: list[Self]
        """
        rows: list[asyncpg.Record] = await connection.fetch(
            """
            SELECT char_id, adventure_id, created_at, extra_xp
            FROM character_adventures
            WHERE char_id = $1
            """,
            char_id,
        )
        return [
            cls(
                connection=connection,
                char_id=row["char_id"],
                adventure_id=row["adventure_id"],
                created_at=row["created_at"],
                extra_xp=row["extra_xp"],
            )
            for row in rows
        ]

    async def save(self) -> None:
        """Insere ou atualiza este vínculo no banco de dados.

        Atualiza ``created_at`` com a data persistida.

        :return: None
        :rtype: None
        :raises RuntimeError: Se a consulta não retornar a data do vínculo.
        :raises asyncpg.PostgresError: Se a operação falhar no banco de dados.
        """
        row: asyncpg.Record | None = await self._connection.fetchrow(
            """
            INSERT INTO character_adventures (
                char_id, adventure_id, created_at, extra_xp
            )
            VALUES ($1, $2, COALESCE($3, CURRENT_DATE), $4)
            ON CONFLICT (char_id, adventure_id) DO UPDATE
            SET created_at = EXCLUDED.created_at,
                extra_xp = EXCLUDED.extra_xp
            RETURNING created_at
            """,
            self.char_id,
            self.adventure_id,
            self.created_at,
            self.extra_xp,
        )
        if row is None:
            raise RuntimeError("Saving a character adventure did not return its date.")
        self.created_at = row["created_at"]
