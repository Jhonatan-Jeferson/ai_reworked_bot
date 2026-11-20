"""Modelo de personagem e operações de persistência."""

from datetime import date as Date
from typing import ClassVar, Self
from uuid import UUID

import asyncpg


class Character:
    """Representa um personagem pertencente a um usuário.

    :ivar _connection: Conexão compartilhada usada pelas operações do modelo.
    :ivar owner: Identificador do usuário proprietário.
    :ivar name: Nome do personagem.
    :ivar character_class: Classe do personagem, armazenada na coluna ``class``.
    :ivar specie: Espécie do personagem.
    :ivar image: Endereço ou referência da imagem do personagem.
    :ivar xp: Experiência do personagem.
    :ivar money: Quantia de dinheiro do personagem.
    :ivar id: Identificador UUID do personagem.
    :ivar created_at: Data de criação do personagem.
    """

    __table_name__: ClassVar[str] = "characters"
    _connection: asyncpg.Connection
    owner: str
    name: str | None
    character_class: str | None
    specie: str | None
    image: str | None
    xp: int
    money: str | None
    id: UUID | None
    created_at: Date | None

    def __init__(
        self,
        connection: asyncpg.Connection,
        owner: str,
        name: str | None = None,
        character_class: str | None = None,
        specie: str | None = None,
        image: str | None = None,
        xp: int = 0,
        money: str | None = None,
        id: UUID | None = None,
        created_at: Date | None = None,
    ) -> None:
        """Inicializa um personagem associado a uma conexão existente.

        :param connection: Conexão ativa a ser reutilizada pelo modelo.
        :param owner: Identificador do usuário proprietário.
        :param name: Nome do personagem.
        :param character_class: Classe do personagem.
        :param specie: Espécie do personagem.
        :param image: Endereço ou referência da imagem.
        :param xp: Experiência inicial.
        :param money: Quantia inicial de dinheiro.
        :param id: UUID existente, ou ``None`` para gerar um novo.
        :param created_at: Data de criação, ou ``None`` para usar a data atual.
        :type connection: asyncpg.Connection
        :type owner: str
        :type name: str | None
        :type character_class: str | None
        :type specie: str | None
        :type image: str | None
        :type xp: int
        :type money: str | None
        :type id: UUID | None
        :type created_at: datetime.date | None
        :return: None
        :rtype: None
        """
        self._connection = connection
        self.owner = owner
        self.name = name
        self.character_class = character_class
        self.specie = specie
        self.image = image
        self.xp = xp
        self.money = money
        self.id = id
        self.created_at = created_at

    @classmethod
    def _from_record(
        cls, connection: asyncpg.Connection, row: asyncpg.Record
    ) -> Self:
        """Cria uma instância a partir de um registro retornado pelo banco.

        :param connection: Conexão ativa a ser associada à instância.
        :param row: Registro contendo as colunas de um personagem.
        :type connection: asyncpg.Connection
        :type row: asyncpg.Record
        :return: Personagem construído com os valores do registro.
        :rtype: Self
        """
        return cls(
            connection=connection,
            id=row["id"],
            owner=row["owner"],
            name=row["name"],
            character_class=row["class"],
            specie=row["specie"],
            image=row["image"],
            xp=row["xp"],
            money=row["money"],
            created_at=row["created_at"],
        )

    @classmethod
    async def get_by_id(
        cls, connection: asyncpg.Connection, character_id: UUID
    ) -> Self | None:
        """Busca um personagem pelo UUID.

        :param connection: Conexão ativa com o banco de dados.
        :param character_id: UUID do personagem a buscar.
        :type connection: asyncpg.Connection
        :type character_id: UUID
        :return: Personagem encontrado ou ``None`` se não existir.
        :rtype: Self | None
        """
        row: asyncpg.Record | None = await connection.fetchrow(
            """
            SELECT id, owner, name, "class", specie, image, xp, money, created_at
            FROM characters
            WHERE id = $1
            """,
            character_id,
        )
        return cls._from_record(connection, row) if row else None

    @classmethod
    async def get_by_owner(cls, connection: asyncpg.Connection, owner: str) -> list[Self]:
        """Lista os personagens de um usuário proprietário.

        :param connection: Conexão ativa com o banco de dados.
        :param owner: Identificador do usuário proprietário.
        :type connection: asyncpg.Connection
        :type owner: str
        :return: Personagens pertencentes ao usuário.
        :rtype: list[Self]
        """
        rows: list[asyncpg.Record] = await connection.fetch(
            """
            SELECT id, owner, name, "class", specie, image, xp, money, created_at
            FROM characters
            WHERE owner = $1
            """,
            owner,
        )
        return [cls._from_record(connection, row) for row in rows]

    @classmethod
    async def get_by_name(cls, connection: asyncpg.Connection, name: str) -> list[Self]:
        """Busca personagens cujo nome contenha o texto informado.

        A comparação não diferencia maiúsculas de minúsculas.

        :param connection: Conexão ativa com o banco de dados.
        :param name: Texto a procurar no nome do personagem.
        :type connection: asyncpg.Connection
        :type name: str
        :return: Personagens com nome correspondente.
        :rtype: list[Self]
        """
        rows: list[asyncpg.Record] = await connection.fetch(
            """
            SELECT id, owner, name, "class", specie, image, xp, money, created_at
            FROM characters
            WHERE name ILIKE '%' || $1 || '%'
            """,
            name,
        )
        return [cls._from_record(connection, row) for row in rows]

    async def save(self) -> None:
        """Insere ou atualiza este personagem no banco de dados.

        Atualiza ``id`` e ``created_at`` com os valores persistidos.

        :return: None
        :rtype: None
        :raises RuntimeError: Se a consulta não retornar os campos gerados.
        :raises asyncpg.PostgresError: Se a operação falhar no banco de dados.
        """
        row: asyncpg.Record | None = await self._connection.fetchrow(
            """
            INSERT INTO characters (
                id, owner, name, "class", specie, image, xp, money, created_at
            )
            VALUES (
                COALESCE($1, gen_random_uuid()), $2, $3, $4, $5, $6, $7, $8,
                COALESCE($9, CURRENT_DATE)
            )
            ON CONFLICT (id) DO UPDATE
            SET owner = EXCLUDED.owner,
                name = EXCLUDED.name,
                "class" = EXCLUDED."class",
                specie = EXCLUDED.specie,
                image = EXCLUDED.image,
                xp = EXCLUDED.xp,
                money = EXCLUDED.money,
                created_at = EXCLUDED.created_at
            RETURNING id, created_at
            """,
            self.id,
            self.owner,
            self.name,
            self.character_class,
            self.specie,
            self.image,
            self.xp,
            self.money,
            self.created_at,
        )
        if row is None:
            raise RuntimeError("Saving a character did not return its generated fields.")
        self.id = row["id"]
        self.created_at = row["created_at"]
