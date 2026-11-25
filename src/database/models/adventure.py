"""Modelo de aventura e operações de persistência."""

from datetime import date as Date
from typing import ClassVar, Self
from uuid import UUID

import asyncpg


class Adventure:
    """Representa uma aventura disponível no banco de dados.

    :ivar _connection: Conexão compartilhada usada pelas operações do modelo.
    :ivar name: Nome da aventura.
    :ivar description: Descrição ou resumo da aventura.
    :ivar adventure_type: Tipo da aventura (ex: missão, caçada).
    :ivar master_id: Identificador do usuário que mestrou a aventura.
    :ivar progression: Progresso associado à aventura.
    :ivar xp: Experiência concedida pela aventura.
    :ivar rewards: Recompensas da aventura.
    :ivar date: Data da aventura.
    :ivar id: Identificador UUID da aventura.
    """

    __table_name__: ClassVar[str] = "adventures"
    _connection: asyncpg.Connection
    name: str | None
    description: str | None
    adventure_type: str | None
    master_id: str | None
    progression: int | None
    xp: int | None
    rewards: str | None
    date: Date | None
    id: UUID | None

    def __init__(
        self,
        connection: asyncpg.Connection,
        name: str | None = None,
        description: str | None = None,
        adventure_type: str | None = None,
        master_id: str | None = None,
        progression: int | None = None,
        xp: int | None = None,
        rewards: str | None = None,
        date: Date | None = None,
        id: UUID | None = None,
    ) -> None:
        """Inicializa uma aventura associada a uma conexão existente.

        :param connection: Conexão ativa a ser reutilizada pelo modelo.
        :param name: Nome da aventura.
        :param description: Descrição da aventura.
        :param adventure_type: Tipo da aventura (ex: missão, caçada).
        :param master_id: Identificador do mestre da aventura.
        :param progression: Progresso associado à aventura.
        :param xp: Experiência concedida.
        :param rewards: Recompensas da aventura.
        :param date: Data da aventura.
        :param id: UUID existente, ou ``None`` para gerar um novo.
        :type connection: asyncpg.Connection
        :type name: str | None
        :type description: str | None
        :type adventure_type: str | None
        :type master_id: str | None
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
        self.description = description
        self.adventure_type = adventure_type
        self.master_id = master_id
        self.progression = progression
        self.xp = xp
        self.rewards = rewards
        self.date = date
        self.id = id

    @property
    def type(self) -> str | None:
        """Retorna o tipo da aventura."""
        return self.adventure_type

    @type.setter
    def type(self, value: str | None) -> None:
        """Define o tipo da aventura."""
        self.adventure_type = value

    @classmethod
    def _from_record(
        cls, connection: asyncpg.Connection, row: asyncpg.Record
    ) -> Self:
        """Cria uma instância a partir de um registro retornado pelo banco.

        :param connection: Conexão ativa a ser associada à instância.
        :param row: Registro contendo as colunas de uma aventura.
        :type connection: asyncpg.Connection
        :type row: asyncpg.Record
        :return: Aventura construída com os valores do registro.
        :rtype: Self
        """
        return cls(
            connection=connection,
            id=row["id"],
            name=row["name"],
            description=row["description"],
            adventure_type=row["type"],
            master_id=row["master_id"],
            progression=row["progression"],
            xp=row["xp"],
            rewards=row["rewards"],
            date=row["date"],
        )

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
            SELECT id, name, description, "type", master_id, progression, xp, rewards, date
            FROM adventures
            WHERE date = $1
            """,
            adventure_date,
        )
        return [cls._from_record(connection, row) for row in rows]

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
            SELECT id, name, description, "type", master_id, progression, xp, rewards, date
            FROM adventures
            WHERE id = $1
            """,
            adventure_id,
        )
        return cls._from_record(connection, row) if row else None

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
            SELECT id, name, description, "type", master_id, progression, xp, rewards, date
            FROM adventures
            WHERE name ILIKE '%' || $1 || '%'
            """,
            name,
        )
        return [cls._from_record(connection, row) for row in rows]

    @classmethod
    async def get_by_master_id(
        cls, connection: asyncpg.Connection, master_id: str
    ) -> list[Self]:
        """Busca aventuras mestradas por um determinado usuário.

        :param connection: Conexão ativa com o banco de dados.
        :param master_id: Identificador do usuário mestre.
        :type connection: asyncpg.Connection
        :type master_id: str
        :return: Aventuras mestradas pelo usuário.
        :rtype: list[Self]
        """
        rows: list[asyncpg.Record] = await connection.fetch(
            """
            SELECT id, name, description, "type", master_id, progression, xp, rewards, date
            FROM adventures
            WHERE master_id = $1
            """,
            master_id,
        )
        return [cls._from_record(connection, row) for row in rows]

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
            INSERT INTO adventures (
                id, name, description, "type", master_id, progression, xp, rewards, date
            )
            VALUES (
                COALESCE($1, gen_random_uuid()), $2, $3, $4, $5, $6, $7, $8, $9
            )
            ON CONFLICT (id) DO UPDATE
            SET name = EXCLUDED.name,
                description = EXCLUDED.description,
                "type" = EXCLUDED."type",
                master_id = EXCLUDED.master_id,
                progression = EXCLUDED.progression,
                xp = EXCLUDED.xp,
                rewards = EXCLUDED.rewards,
                date = EXCLUDED.date
            RETURNING id
            """,
            self.id,
            self.name,
            self.description,
            self.adventure_type,
            self.master_id,
            self.progression,
            self.xp,
            self.rewards,
            self.date,
        )
        if row is None:
            raise RuntimeError("Saving an adventure did not return its generated ID.")
        self.id = row["id"]
