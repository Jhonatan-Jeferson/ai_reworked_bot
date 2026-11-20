"""Modelo de aventura e operações de persistência."""

from datetime import date as Date
from typing import ClassVar, Self
from uuid import UUID

import asyncpg


class Adventure:
    """Representa uma aventura disponível no banco de dados.

    :ivar _connection: Conexão compartilhada usada pelas operações do modelo.
    :ivar name: Nome da aventura.
    :ivar progression: Progresso associado à aventura.
    :ivar xp: Experiência concedida pela aventura.
    :ivar rewards: Recompensas da aventura.
    :ivar date: Data da aventura.
    :ivar id: Identificador UUID da aventura.
    """

    __table_name__: ClassVar[str] = "adventures"
    _connection: asyncpg.Connection
    name: str | None
    progression: int | None
    xp: int | None
    rewards: str | None
    date: Date | None
    id: UUID | None

    def __init__(
        self,
        connection: asyncpg.Connection,
        name: str | None = None,
        progression: int | None = None,
        xp: int | None = None,
        rewards: str | None = None,
        date: Date | None = None,
        id: UUID | None = None,
    ) -> None:
        """Inicializa uma aventura associada a uma conexão existente.

        :param connection: Conexão ativa a ser reutilizada pelo modelo.
        :param name: Nome da aventura.
        :param progression: Progresso associado à aventura.
        :param xp: Experiência concedida.
        :param rewards: Recompensas da aventura.
        :param date: Data da aventura.
        :param id: UUID existente, ou ``None`` para gerar um novo.
        :type connection: asyncpg.Connection
        :type name: str | None
        :type progression: int | None
        :type xp: int | None
        :type rewards: str | None
        :type date: datetime.date | None
        :type id: UUID | None
        :return: None
        :rtype: None
        """
        self._connection = connection
        self.name = name
        self.progression = progression
        self.xp = xp
        self.rewards = rewards
        self.date = date
        self.id = id

    @classmethod
    async def get_by_date(
        cls, connection: asyncpg.Connection, adventure_date: Date
    ) -> list[Self]:
        """Busca aventuras pela data.

        :param connection: Conexão ativa com o banco de dados.
        :param adventure_date: Data exata a consultar.
        :type connection: asyncpg.Connection
        :type adventure_date: datetime.date
        :return: Aventuras registradas nessa data.
        :rtype: list[Self]
        """
        rows: list[asyncpg.Record] = await connection.fetch(
            """
            SELECT id, name, progression, xp, rewards, date
            FROM adventures
            WHERE date = $1
            """,
            adventure_date,
        )
        return [
            cls(
                connection=connection,
                id=row["id"],
                name=row["name"],
                progression=row["progression"],
                xp=row["xp"],
                rewards=row["rewards"],
                date=row["date"],
            )
            for row in rows
        ]

    @classmethod
    async def get_by_id(
        cls, connection: asyncpg.Connection, adventure_id: UUID
    ) -> Self | None:
        """Busca uma aventura pelo UUID.

        :param connection: Conexão ativa com o banco de dados.
        :param adventure_id: UUID da aventura a buscar.
        :type connection: asyncpg.Connection
        :type adventure_id: UUID
        :return: Aventura encontrada ou ``None`` se não existir.
        :rtype: Self | None
        """
        row: asyncpg.Record | None = await connection.fetchrow(
            """
            SELECT id, name, progression, xp, rewards, date
            FROM adventures
            WHERE id = $1
            """,
            adventure_id,
        )
        return (
            cls(
                connection=connection,
                id=row["id"],
                name=row["name"],
                progression=row["progression"],
                xp=row["xp"],
                rewards=row["rewards"],
                date=row["date"],
            )
            if row
            else None
        )

    @classmethod
    async def get_by_name(cls, connection: asyncpg.Connection, name: str) -> list[Self]:
        """Busca aventuras cujo nome contenha o texto informado.

        A comparação não diferencia maiúsculas de minúsculas.

        :param connection: Conexão ativa com o banco de dados.
        :param name: Texto a procurar no nome da aventura.
        :type connection: asyncpg.Connection
        :type name: str
        :return: Aventuras com nome correspondente.
        :rtype: list[Self]
        """
        rows: list[asyncpg.Record] = await connection.fetch(
            """
            SELECT id, name, progression, xp, rewards, date
            FROM adventures
            WHERE name ILIKE '%' || $1 || '%'
            """,
            name,
        )
        return [
            cls(
                connection=connection,
                id=row["id"],
                name=row["name"],
                progression=row["progression"],
                xp=row["xp"],
                rewards=row["rewards"],
                date=row["date"],
            )
            for row in rows
        ]

    async def save(self) -> None:
        """Insere ou atualiza esta aventura no banco de dados.

        Atualiza ``id`` com o identificador gerado ou persistido.

        :return: None
        :rtype: None
        :raises RuntimeError: Se a consulta não retornar o identificador.
        :raises asyncpg.PostgresError: Se a operação falhar no banco de dados.
        """
        row: asyncpg.Record | None = await self._connection.fetchrow(
            """
            INSERT INTO adventures (id, name, progression, xp, rewards, date)
            VALUES (COALESCE($1, gen_random_uuid()), $2, $3, $4, $5, $6)
            ON CONFLICT (id) DO UPDATE
            SET name = EXCLUDED.name,
                progression = EXCLUDED.progression,
                xp = EXCLUDED.xp,
                rewards = EXCLUDED.rewards,
                date = EXCLUDED.date
            RETURNING id
            """,
            self.id,
            self.name,
            self.progression,
            self.xp,
            self.rewards,
            self.date,
        )
        if row is None:
            raise RuntimeError("Saving an adventure did not return its generated ID.")
        self.id = row["id"]
