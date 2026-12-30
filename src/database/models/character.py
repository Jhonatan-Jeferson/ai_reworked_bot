"""Modelo de personagem e operações de persistência."""

from bisect import bisect_right
from datetime import date as Date
from typing import ClassVar, Self
from uuid import UUID

import asyncpg

from .user import User


class Character:
    """Representa um personagem pertencente a um usuário.

    :ivar _pool: Pool PostgreSQL usado pelas operações do modelo.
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
    _pool: asyncpg.Pool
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
        pool: asyncpg.Pool,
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
        """Inicializa um personagem associado a um pool PostgreSQL.

        :param pool: Pool usado pelas operações do modelo.
        :param owner: Identificador do usuário proprietário.
        :param name: Nome do personagem.
        :param character_class: Classe do personagem.
        :param specie: Espécie do personagem.
        :param image: Endereço ou referência da imagem.
        :param xp: Experiência inicial.
        :param money: Quantia inicial de dinheiro.
        :param id: UUID existente, ou ``None`` para gerar um novo.
        :param created_at: Data de criação, ou ``None`` para usar a data atual.
        :type pool: asyncpg.Pool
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
        self._pool = pool
        self.owner = owner
        self.name = name
        self.character_class = character_class
        self.specie = specie
        self.image = image or "https://blob.squarecloud.dev/pub/384443501775028242/MidgardRPG/Silhouette.png"
        self.xp = xp
        self.money = money
        self.id = id
        self.created_at = created_at

    @property
    def level(self) -> int:
        """Calcula o nível do personagem a partir da experiência acumulada."""
        thresholds = (
            3,
            12,
            21,
            30,
            42,
            54,
            66,
            78,
            93,
            108,
            123,
            138,
            156,
            174,
            192,
            210,
            231,
            252,
            273,
        )
        return bisect_right(thresholds, self.xp) + 1

    @property
    def rank(self) -> str:
        """Calcula o rank do personagem a partir da experiência acumulada."""
        ranks = (
            (273, "Senhor da Guerra"),
            (210, "General"),
            (138, "Comandante"),
            (78, "Capitão"),
            (30, "Batedor"),
            (12, "Membro"),
        )
        return next(
            (rank for threshold, rank in ranks if self.xp >= threshold),
            "Aprendiz",
        )

    @classmethod
    def _from_record(
        cls, pool: asyncpg.Pool, row: asyncpg.Record
    ) -> Self:
        """Cria uma instância a partir de um registro retornado pelo banco.

        :param pool: Pool a ser associado à instância.
        :param row: Registro contendo as colunas de um personagem.
        :type pool: asyncpg.Pool
        :type row: asyncpg.Record
        :return: Personagem construído com os valores do registro.
        :rtype: Self
        """
        return cls(
            pool=pool,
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
        cls, pool: asyncpg.Pool, character_id: UUID
    ) -> Self | None:
        """Busca um personagem pelo UUID.

        :param pool: Pool de conexões com o banco de dados.
        :param character_id: UUID do personagem a buscar.
        :type pool: asyncpg.Pool
        :type character_id: UUID
        :return: Personagem encontrado ou ``None`` se não existir.
        :rtype: Self | None
        """
        row: asyncpg.Record | None = await pool.fetchrow(
            """
            SELECT id, owner, name, "class", specie, image, xp, money, created_at
            FROM characters
            WHERE id = $1
            """,
            character_id,
        )
        return cls._from_record(pool, row) if row else None

    @classmethod
    async def get_by_owner(cls, pool: asyncpg.Pool, owner: str) -> list[Self]:
        """Lista os personagens de um usuário proprietário.

        :param pool: Pool de conexões com o banco de dados.
        :param owner: Identificador do usuário proprietário.
        :type pool: asyncpg.Pool
        :type owner: str
        :return: Personagens pertencentes ao usuário.
        :rtype: list[Self]
        """
        rows: list[asyncpg.Record] = await pool.fetch(
            """
            SELECT id, owner, name, "class", specie, image, xp, money, created_at
            FROM characters
            WHERE owner = $1
            ORDER BY created_at, id
            """,
            owner,
        )
        return [cls._from_record(pool, row) for row in rows]

    @classmethod
    async def get_by_owner_and_position(
        cls,
        pool: asyncpg.Pool,
        owner: str,
        position: int,
    ) -> Self | None:
        """Busca a posição 1-based na lista de personagens do proprietário."""
        row: asyncpg.Record | None = await pool.fetchrow(
            """
            SELECT id, owner, name, "class", specie, image, xp, money, created_at
            FROM characters
            WHERE owner = $1
            ORDER BY created_at, id
            LIMIT 1 OFFSET $2
            """,
            owner,
            position - 1,
        )
        return cls._from_record(pool, row) if row else None

    @classmethod
    async def get_by_name(cls, pool: asyncpg.Pool, name: str) -> list[Self]:
        """Busca personagens cujo nome contenha o texto informado.

        A comparação não diferencia maiúsculas de minúsculas.

        :param pool: Pool de conexões com o banco de dados.
        :param name: Texto a procurar no nome do personagem.
        :type pool: asyncpg.Pool
        :type name: str
        :return: Personagens com nome correspondente.
        :rtype: list[Self]
        """
        rows: list[asyncpg.Record] = await pool.fetch(
            """
            SELECT id, owner, name, "class", specie, image, xp, money, created_at
            FROM characters
            WHERE name ILIKE '%' || $1 || '%'
            ORDER BY created_at
            """,
            name,
        )
        return [cls._from_record(pool, row) for row in rows]

    async def save(self) -> None:
        """Insere ou atualiza este personagem no banco de dados.

        Garante a existência do usuário proprietário antes de inserir um
        personagem novo.
        Atualiza ``id`` e ``created_at`` com os valores persistidos.

        :return: None
        :rtype: None
        :raises RuntimeError: Se a consulta não retornar os campos gerados.
        :raises asyncpg.PostgresError: Se a operação falhar no banco de dados.
        """
        if self.id is None:
            await User.get_by_id(self._pool, self.owner)

        row: asyncpg.Record | None = await self._pool.fetchrow(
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

    async def update_money(
        self,
        money: str,
        transaction_type: str,
        amount_copper: int,
        message_url: str | None = None,
    ) -> bool:
        """Atualiza o saldo e registra a movimentação em peças de cobre."""
        if self.id is None:
            return False
        row: asyncpg.Record | None = await self._pool.fetchrow(
            """
            WITH updated_character AS (
                UPDATE characters
                SET money = $3
                WHERE id = $1
                  AND owner = $2
                  AND money IS NOT DISTINCT FROM $4
                RETURNING id
            )
            INSERT INTO bank_transactions (
                character_id, "type", amount, message_url
            )
            SELECT id, $5, $6, $7
            FROM updated_character
            RETURNING character_id
            """,
            self.id,
            self.owner,
            money,
            self.money,
            transaction_type,
            amount_copper,
            message_url,
        )
        if row is None:
            return False
        self.money = money
        return True

    async def update_xp(
        self,
        amount: int,
        description: str,
        created_at: Date | None = None,
    ) -> bool:
        """Atualiza a XP e registra o lançamento avulso atomicamente."""
        if self.id is None:
            return False
        row: asyncpg.Record | None = await self._pool.fetchrow(
            """
            WITH updated_character AS (
                UPDATE characters
                SET xp = (xp::bigint + $3)::integer
                WHERE id = $1
                  AND owner = $2
                  AND xp::bigint + $3 BETWEEN 0 AND 2147483647
                RETURNING id, xp
            ),
            recorded_change AS (
                INSERT INTO character_adventures (
                    char_id, adventure_id, created_at, extra_xp, description
                )
                SELECT id, NULL, COALESCE($4, CURRENT_DATE), $3, $5
                FROM updated_character
                RETURNING char_id
            )
            SELECT updated_character.xp
            FROM updated_character
            JOIN recorded_change ON recorded_change.char_id = updated_character.id
            """,
            self.id,
            self.owner,
            amount,
            created_at,
            description,
        )
        if row is None:
            return False
        self.xp = row["xp"]
        return True

    async def update_image(self, image: str) -> bool:
        """Atualiza a imagem deste personagem."""
        if self.id is None:
            return False
        row: asyncpg.Record | None = await self._pool.fetchrow(
            """
            UPDATE characters
            SET image = $3
            WHERE id = $1 AND owner = $2
            RETURNING id
            """,
            self.id,
            self.owner,
            image,
        )
        if row is None:
            return False
        self.image = image
        return True

    async def update_profile(
        self,
        name: str,
        character_class: str | None,
        specie: str | None,
        image: str | None,
    ) -> bool:
        """Atualiza nome, classe, espécie e imagem deste personagem."""
        if self.id is None:
            return False
        row: asyncpg.Record | None = await self._pool.fetchrow(
            """
            UPDATE characters
            SET name = $3, "class" = $4, specie = $5, image = $6
            WHERE id = $1 AND owner = $2
            RETURNING id
            """,
            self.id,
            self.owner,
            name,
            character_class,
            specie,
            image,
        )
        if row is None:
            return False
        self.name = name
        self.character_class = character_class
        self.specie = specie
        self.image = image
        return True

    async def delete(self) -> bool:
        """Exclui este personagem pelo UUID e proprietário.

        :return: ``True`` se um registro foi excluído; caso contrário ``False``.
        :rtype: bool
        :raises asyncpg.PostgresError: Se a operação falhar no banco de dados.
        """
        if self.id is None:
            return False
        status = await self._pool.execute(
            "DELETE FROM characters WHERE id = $1 AND owner = $2",
            self.id,
            self.owner,
        )
        return status.endswith(" 1")
