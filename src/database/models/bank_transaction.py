"""Modelo de transação bancária e operações de persistência."""

from datetime import datetime as DateTime
from typing import ClassVar, Self
from uuid import UUID

import asyncpg


class BankTransaction:
    """Representa uma movimentação financeira de um personagem para extrato.

    :ivar _connection: Conexão compartilhada usada pelas operações do modelo.
    :ivar character_id: UUID do personagem associado à transação.
    :ivar transaction_type: Tipo de operação (deposito, saque, etc.).
    :ivar amount: Quantia movimentada (em peças de cobre).
    :ivar message_url: Link da mensagem de comprovante no Discord.
    :ivar id: Identificador UUID da transação.
    :ivar created_at: Data e hora do registro da transação.
    """

    __table_name__: ClassVar[str] = "bank_transactions"
    _connection: asyncpg.Connection
    character_id: UUID
    transaction_type: str
    amount: int | None
    message_url: str | None
    id: UUID | None
    created_at: DateTime | None

    def __init__(
        self,
        connection: asyncpg.Connection,
        character_id: UUID,
        transaction_type: str,
        amount: int | None = None,
        message_url: str | None = None,
        id: UUID | None = None,
        created_at: DateTime | None = None,
    ) -> None:
        """Inicializa uma transação associada a uma conexão existente.

        :param connection: Conexão ativa a ser reutilizada pelo modelo.
        :param character_id: UUID do personagem.
        :param transaction_type: Tipo de transação bancária (deposito, saque, etc.).
        :param amount: Valor em peças de cobre (ou None em operações como renomear).
        :param message_url: Link da mensagem no Discord.
        :param id: UUID existente, ou ``None`` para gerar um novo.
        :param created_at: Data e hora do registro, ou ``None`` para usar o momento atual.
        :type connection: asyncpg.Connection
        :type character_id: UUID
        :type transaction_type: str
        :type amount: int | None
        :type message_url: str | None
        :type id: UUID | None
        :type created_at: datetime.datetime | None
        :return: None
        :rtype: None
        """
        self._connection = connection
        self.character_id = character_id
        self.transaction_type = transaction_type
        self.amount = amount
        self.message_url = message_url
        self.id = id
        self.created_at = created_at

    @property
    def type(self) -> str:
        """Retorna o tipo da transação."""
        return self.transaction_type

    @type.setter
    def type(self, value: str) -> None:
        """Define o tipo da transação."""
        self.transaction_type = value

    @classmethod
    def _from_record(
        cls, connection: asyncpg.Connection, row: asyncpg.Record
    ) -> Self:
        """Cria uma instância a partir de um registro retornado pelo banco.

        :param connection: Conexão ativa a ser associada à instância.
        :param row: Registro contendo as colunas de uma transação.
        :type connection: asyncpg.Connection
        :type row: asyncpg.Record
        :return: Transação construída com os valores do registro.
        :rtype: Self
        """
        return cls(
            connection=connection,
            id=row["id"],
            character_id=row["character_id"],
            transaction_type=row["type"],
            amount=row["amount"],
            message_url=row["message_url"],
            created_at=row["created_at"],
        )

    @classmethod
    async def get_by_id(
        cls, connection: asyncpg.Connection, transaction_id: UUID
    ) -> Self | None:
        """Busca uma transação pelo UUID.

        :param connection: Conexão ativa com o banco de dados.
        :param transaction_id: UUID da transação a buscar.
        :type connection: asyncpg.Connection
        :type transaction_id: UUID
        :return: Transação encontrada ou ``None`` se não existir.
        :rtype: Self | None
        """
        row: asyncpg.Record | None = await connection.fetchrow(
            """
            SELECT id, character_id, "type", amount, message_url, created_at
            FROM bank_transactions
            WHERE id = $1
            """,
            transaction_id,
        )
        return cls._from_record(connection, row) if row else None

    @classmethod
    async def get_by_character_id(
        cls, connection: asyncpg.Connection, character_id: UUID, limit: int = 30
    ) -> list[Self]:
        """Lista as transações de um personagem ordenadas da mais recente para a mais antiga.

        :param connection: Conexão ativa com o banco de dados.
        :param character_id: UUID do personagem.
        :param limit: Limite máximo de transações retornadas.
        :type connection: asyncpg.Connection
        :type character_id: UUID
        :type limit: int
        :return: Lista de transações do personagem.
        :rtype: list[Self]
        """
        rows: list[asyncpg.Record] = await connection.fetch(
            """
            SELECT id, character_id, "type", amount, message_url, created_at
            FROM bank_transactions
            WHERE character_id = $1
            ORDER BY created_at DESC
            LIMIT $2
            """,
            character_id,
            limit,
        )
        return [cls._from_record(connection, row) for row in rows]

    async def save(self) -> None:
        """Insere ou atualiza esta transação no banco de dados.

        Atualiza ``id`` e ``created_at`` com os valores gerados/persistidos.

        :return: None
        :rtype: None
        :raises RuntimeError: Se a consulta não retornar os campos gerados.
        :raises asyncpg.PostgresError: Se a operação falhar no banco de dados.
        """
        row: asyncpg.Record | None = await self._connection.fetchrow(
            """
            INSERT INTO bank_transactions (
                id, character_id, "type", amount, message_url, created_at
            )
            VALUES (
                COALESCE($1, gen_random_uuid()), $2, $3, $4, $5,
                COALESCE($6, CURRENT_TIMESTAMP)
            )
            ON CONFLICT (id) DO UPDATE
            SET character_id = EXCLUDED.character_id,
                "type" = EXCLUDED."type",
                amount = EXCLUDED.amount,
                message_url = EXCLUDED.message_url,
                created_at = EXCLUDED.created_at
            RETURNING id, created_at
            """,
            self.id,
            self.character_id,
            self.transaction_type,
            self.amount,
            self.message_url,
            self.created_at,
        )
        if row is None:
            raise RuntimeError("Saving a bank transaction did not return generated fields.")
        self.id = row["id"]
        self.created_at = row["created_at"]
