"""Modelo de vínculo entre usuários e aventuras."""

from datetime import date as Date
from typing import ClassVar, Self
from uuid import UUID

import asyncpg


class UserAdventure:
    """Representa o vínculo entre um usuário e uma aventura.

    :ivar _connection: Conexão compartilhada usada pelas operações do modelo.
    :ivar user_id: Identificador do usuário.
    :ivar adventure_id: UUID da aventura.
    :ivar created_at: Data em que o vínculo foi criado.
    :ivar extra_progression: Progresso adicional registrado para o vínculo.
    """

    __table_name__: ClassVar[str] = "user_adventures"
    _connection: asyncpg.Connection
    user_id: str
    adventure_id: UUID
    created_at: Date | None
    extra_progression: int | None

    def __init__(
        self,
        connection: asyncpg.Connection,
        user_id: str,
        adventure_id: UUID,
        created_at: Date | None = None,
        extra_progression: int | None = None,
    ) -> None:
        """Inicializa o vínculo associado a uma conexão existente.

        :param connection: Conexão ativa a ser reutilizada pelo modelo.
        :param user_id: Identificador do usuário.
        :param adventure_id: UUID da aventura.
        :param created_at: Data do vínculo; usa a data atual ao salvar se omitida.
        :param extra_progression: Progresso adicional registrado.
        :type connection: asyncpg.Connection
        :type user_id: str
        :type adventure_id: UUID
        :type created_at: datetime.date | None
        :type extra_progression: int | None
        :return: None
        :rtype: None
        """
        self._connection = connection
        self.user_id = user_id
        self.adventure_id = adventure_id
        self.created_at = created_at
        self.extra_progression = extra_progression

    @classmethod
    async def get_by_user_id(
        cls, connection: asyncpg.Connection, user_id: str
    ) -> list[Self]:
        """Lista os vínculos de aventura de um usuário.

        :param connection: Conexão ativa com o banco de dados.
        :param user_id: Identificador do usuário.
        :type connection: asyncpg.Connection
        :type user_id: str
        :return: Vínculos encontrados para o usuário.
        :rtype: list[Self]
        """
        rows: list[asyncpg.Record] = await connection.fetch(
            """
            SELECT user_id, adventure_id, created_at, extra_progression
            FROM user_adventures
            WHERE user_id = $1
            """,
            user_id,
        )
        return [
            cls(
                connection=connection,
                user_id=row["user_id"],
                adventure_id=row["adventure_id"],
                created_at=row["created_at"],
                extra_progression=row["extra_progression"],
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
            INSERT INTO user_adventures (
                user_id, adventure_id, created_at, extra_progression
            )
            VALUES ($1, $2, COALESCE($3, CURRENT_DATE), $4)
            ON CONFLICT (user_id, adventure_id) DO UPDATE
            SET created_at = EXCLUDED.created_at,
                extra_progression = EXCLUDED.extra_progression
            RETURNING created_at
            """,
            self.user_id,
            self.adventure_id,
            self.created_at,
            self.extra_progression,
        )
        if row is None:
            raise RuntimeError("Saving a user adventure did not return its date.")
        self.created_at = row["created_at"]
