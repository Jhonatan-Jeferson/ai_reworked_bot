"""Migra os documentos antigos do MongoDB do Krig e do Rog para o PostgreSQL.

Execute da raiz do projeto com ``MONGODB_URI`` e as variáveis DATABASE_* definidas.
Use ``--dry-run`` para validar e contar os documentos sem gravar no PostgreSQL.
"""
import dotenv

dotenv.load_dotenv()

import argparse
import asyncio
import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

import asyncpg
from pymongo import MongoClient

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from database.connection import get_database_connection

SILHOUETTE_IMAGE = (
    "https://blob.squarecloud.dev/pub/384443501775028242/"
    "MidgardRPG/Silhouette.png"
)
MIGRATION_ADVENTURE_ID = uuid5(NAMESPACE_URL, "midgard-mongodb-migration")


@dataclass(frozen=True)
class CharacterImport:
    owner: str
    name: str
    aliases: tuple[str, ...]
    occurrence: int
    character_class: str | None
    specie: str | None
    image: str
    xp: int
    money: str | None


@dataclass(frozen=True)
class MigrationData:
    users: dict[str, int]
    owners: set[str]
    characters: list[CharacterImport]
    ignored_invalid_owner_records: dict[str, int]


def _snowflake_owner(document: Mapping[str, Any]) -> str | None:
    owner = document.get("owner")
    if isinstance(owner, bool) or not isinstance(owner, (int, str)):
        return None
    owner_id = str(owner).strip()
    if not owner_id.isascii() or not owner_id.isdecimal():
        return None
    return owner_id


def _required_name(
    document: Mapping[str, Any], fields: Sequence[str], context: str
) -> str:
    for field in fields:
        value = document.get(field)
        if isinstance(value, str) and value.strip():
            return value.strip()
    raise ValueError(f"{context}: nome do personagem ausente ou inválido.")


def _documents_by_identity(
    documents: Sequence[Mapping[str, Any]],
    name_fields: Sequence[str],
    source: str,
) -> dict[tuple[str, str], list[Mapping[str, Any]]]:
    indexed: dict[tuple[str, str], list[Mapping[str, Any]]] = {}
    for index, document in enumerate(documents):
        context = f"{source}[{index}]"
        owner = _snowflake_owner(document)
        if owner is None:
            continue
        name = _required_name(document, name_fields, context)
        normalized_name = name.casefold()
        key = (owner, normalized_name)
        indexed.setdefault(key, []).append(document)
    return indexed


def _first_value(
    primary: Mapping[str, Any] | None,
    secondary: Mapping[str, Any] | None,
    fields: Sequence[str],
) -> Any:
    for document in (primary, secondary):
        if document is None:
            continue
        for field in fields:
            value = document.get(field)
            if value is not None and value != "":
                return value
    return None


def _optional_text(value: Any, field: str, context: str) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ValueError(f"{context}: {field} deve ser texto.")
    return value.strip() or None


def _nonnegative_int(value: Any, field: str, context: str) -> int:
    if value is None:
        return 0
    if isinstance(value, bool):
        raise ValueError(f"{context}: {field} deve ser um inteiro não negativo.")
    if isinstance(value, int):
        result = value
    elif isinstance(value, str) and value.strip().isdecimal():
        result = int(value.strip())
    else:
        raise ValueError(f"{context}: {field} deve ser um inteiro não negativo.")
    if not 0 <= result <= 2_147_483_647:
        raise ValueError(f"{context}: {field} está fora do limite suportado.")
    return result


def _balance(value: Any, context: str) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError(f"{context}: saldo deve ser um inteiro não negativo.")
    if isinstance(value, int):
        amount = value
    elif isinstance(value, str) and value.strip().isdecimal():
        amount = int(value.strip())
    else:
        raise ValueError(f"{context}: saldo deve ser um inteiro não negativo.")
    if amount < 0:
        raise ValueError(f"{context}: saldo não pode ser negativo.")
    return str(amount)


def merge_characters(
    rog_documents: Sequence[Mapping[str, Any]],
    krig_documents: Sequence[Mapping[str, Any]],
) -> list[CharacterImport]:
    """Une ocorrências por proprietário/nome, mantendo homônimos e priorizando Krig."""
    rog = _documents_by_identity(rog_documents, ("name",), "Rog Fichas")
    krig = _documents_by_identity(krig_documents, ("char", "name"), "Krig Imagens")
    merged: list[CharacterImport] = []

    for owner, normalized_name in sorted(rog.keys() | krig.keys()):
        rog_matches = rog.get((owner, normalized_name), [])
        krig_matches = krig.get((owner, normalized_name), [])

        for occurrence in range(max(len(rog_matches), len(krig_matches))):
            rog_document = (
                rog_matches[occurrence] if occurrence < len(rog_matches) else None
            )
            krig_document = (
                krig_matches[occurrence]
                if occurrence < len(krig_matches)
                else None
            )
            context = f"personagem do proprietário {owner}"

            if krig_document is not None:
                name = _required_name(krig_document, ("char", "name"), "Krig Imagens")
            else:
                name = _required_name(rog_document or {}, ("name",), "Rog Fichas")

            aliases_list: list[str] = []
            if krig_document is not None:
                aliases_list.append(
                    _required_name(krig_document, ("char", "name"), "Krig Imagens")
                )
            if rog_document is not None:
                aliases_list.append(
                    _required_name(rog_document, ("name",), "Rog Fichas")
                )
            aliases = tuple(
                dict.fromkeys(alias.casefold() for alias in aliases_list)
            )

            character_class = _optional_text(
                _first_value(
                    krig_document,
                    rog_document,
                    ("class", "classe", "character_class"),
                ),
                "classe",
                context,
            )
            specie = _optional_text(
                _first_value(
                    krig_document,
                    rog_document,
                    ("specie", "species", "race"),
                ),
                "espécie",
                context,
            )
            image = _optional_text(
                _first_value(krig_document, rog_document, ("imagem", "image")),
                "imagem",
                context,
            )
            xp = _nonnegative_int(
                _first_value(krig_document, rog_document, ("xp",)),
                "xp",
                context,
            )
            money = _balance(
                _first_value(krig_document, rog_document, ("saldo", "money")),
                context,
            )

            merged.append(
                CharacterImport(
                    owner=owner,
                    name=name,
                    aliases=aliases,
                    occurrence=occurrence,
                    character_class=character_class,
                    specie=specie,
                    image=image or SILHOUETTE_IMAGE,
                    xp=xp,
                    money=money,
                )
            )
    return merged


def build_migration_data(
    krig_documents: Sequence[Mapping[str, Any]],
    rog_characters: Sequence[Mapping[str, Any]],
    rog_users: Sequence[Mapping[str, Any]],
) -> MigrationData:
    source_documents = {
        "Krig Imagens": krig_documents,
        "Rog Fichas": rog_characters,
        "Rog Person": rog_users,
    }
    valid_documents: dict[str, list[Mapping[str, Any]]] = {}
    ignored_invalid_owner_records: dict[str, int] = {}
    for source, documents in source_documents.items():
        valid: list[Mapping[str, Any]] = []
        ignored_count = 0
        for document in documents:
            if _snowflake_owner(document) is None:
                ignored_count += 1
            else:
                valid.append(document)
        valid_documents[source] = valid
        if ignored_count:
            ignored_invalid_owner_records[source] = ignored_count

    users: dict[str, int] = {}
    for index, document in enumerate(valid_documents["Rog Person"]):
        context = f"Rog Person[{index}]"
        owner = _snowflake_owner(document)
        if owner is None:
            continue
        if owner in users:
            raise ValueError(f"{context}: perfil duplicado para o mesmo proprietário.")
        users[owner] = _nonnegative_int(
            document.get("progress"), "progress", context
        )

    characters = merge_characters(
        valid_documents["Rog Fichas"],
        valid_documents["Krig Imagens"],
    )
    owners = set(users)
    owners.update(character.owner for character in characters)
    for document in valid_documents["Krig Imagens"]:
        owner = _snowflake_owner(document)
        if owner is not None:
            owners.add(owner)
    return MigrationData(
        users=users,
        owners=owners,
        characters=characters,
        ignored_invalid_owner_records=ignored_invalid_owner_records,
    )


def read_mongodb_data(
    mongo_uri: str, database_name: str
) -> MigrationData:
    with MongoClient(mongo_uri, serverSelectionTimeoutMS=10_000) as client:
        client.admin.command("ping")
        database = client[database_name]
        krig_documents = list(database["Imagens"].find({}).sort("_id", 1))
        rog_characters = list(database["Fichas"].find({}).sort("_id", 1))
        rog_users = list(database["Person"].find({}).sort("_id", 1))

    if not krig_documents and not rog_characters and not rog_users:
        raise RuntimeError("As coleções MongoDB estão vazias; nenhuma migração foi feita.")
    return build_migration_data(krig_documents, rog_characters, rog_users)


async def _existing_character_ids(
    connection: asyncpg.Connection,
) -> dict[tuple[str, str], list[UUID]]:
    rows = await connection.fetch("SELECT id, owner, name FROM characters")
    indexed: dict[tuple[str, str], list[UUID]] = {}
    for row in rows:
        name = row["name"]
        if name:
            key = (row["owner"], name.strip().casefold())
            indexed.setdefault(key, []).append(row["id"])
    for character_ids in indexed.values():
        character_ids.sort()
    return indexed


async def save_to_postgresql(data: MigrationData) -> None:
    connection = await get_database_connection()
    try:
        async with connection.transaction():
            existing = await _existing_character_ids(connection)
            existing_ids = {
                character_id
                for character_ids in existing.values()
                for character_id in character_ids
            }
            selected_existing: set[UUID] = set()
            character_ids: dict[tuple[str, str, int], UUID] = {}

            for character in data.characters:
                stable_id = uuid5(
                    NAMESPACE_URL,
                    f"midgard-mongodb-character:{character.owner}:"
                    f"{character.name.casefold()}:{character.occurrence}",
                )
                matches = {
                    character_id
                    for alias in character.aliases
                    for character_id in existing.get((character.owner, alias), [])
                }
                if stable_id in existing_ids:
                    character_id = stable_id
                else:
                    available_matches = matches - selected_existing
                    character_id = (
                        min(available_matches) if available_matches else stable_id
                    )
                selected_existing.add(character_id)
                character_ids[
                    (character.owner, character.name.casefold(), character.occurrence)
                ] = character_id

            for owner in sorted(data.owners):
                progress = data.users.get(owner)
                await connection.execute(
                    """
                    INSERT INTO users (id, progress)
                    VALUES ($1, COALESCE($2, 0))
                    ON CONFLICT (id) DO UPDATE
                    SET progress = COALESCE($2, users.progress, 0)
                    """,
                    owner,
                    progress,
                )

            for character in data.characters:
                await connection.execute(
                    """
                    INSERT INTO characters (
                        id, owner, name, "class", specie, image, xp, money
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                    ON CONFLICT (id) DO UPDATE
                    SET owner = EXCLUDED.owner,
                        name = EXCLUDED.name,
                        "class" = EXCLUDED."class",
                        specie = EXCLUDED.specie,
                        image = EXCLUDED.image,
                        xp = EXCLUDED.xp,
                        money = EXCLUDED.money
                    """,
                    character_ids[
                        (
                            character.owner,
                            character.name.casefold(),
                            character.occurrence,
                        )
                    ],
                    character.owner,
                    character.name,
                    character.character_class,
                    character.specie,
                    character.image,
                    character.xp,
                    character.money,
                )

            await connection.execute(
                """
                INSERT INTO adventures (
                    id, name, description, "type", progression, xp, date
                )
                VALUES (
                    $1, 'Migração',
                    'Pontos acumulados preservados na migração dos dados antigos.',
                    'Migração', 0, 0, CURRENT_DATE
                )
                ON CONFLICT (id) DO UPDATE
                SET name = EXCLUDED.name,
                    description = EXCLUDED.description,
                    "type" = EXCLUDED."type",
                    progression = 0,
                    xp = 0
                """,
                MIGRATION_ADVENTURE_ID,
            )

            for character in data.characters:
                await connection.execute(
                    """
                    INSERT INTO character_adventures (
                        char_id, adventure_id, extra_xp, description
                    )
                    VALUES ($1, $2, $3, 'XP preservada na migração.')
                    ON CONFLICT (char_id, adventure_id)
                        WHERE adventure_id IS NOT NULL
                    DO UPDATE SET
                        extra_xp = EXCLUDED.extra_xp,
                        description = EXCLUDED.description
                    """,
                    character_ids[
                        (
                            character.owner,
                            character.name.casefold(),
                            character.occurrence,
                        )
                    ],
                    MIGRATION_ADVENTURE_ID,
                    character.xp,
                )

            for owner, progress in data.users.items():
                await connection.execute(
                    """
                    INSERT INTO user_adventures (
                        user_id, adventure_id, extra_progression, description
                    )
                    VALUES ($1, $2, $3, 'PA preservados na migração.')
                    ON CONFLICT (user_id, adventure_id)
                        WHERE adventure_id IS NOT NULL
                    DO UPDATE SET
                        extra_progression = EXCLUDED.extra_progression,
                        description = EXCLUDED.description
                    """,
                    owner,
                    MIGRATION_ADVENTURE_ID,
                    progress,
                )
    finally:
        await connection.close()


def main() -> None:
    if find_spec("dotenv") is not None:
        from dotenv import load_dotenv

        load_dotenv(PROJECT_ROOT / ".env")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="valida e conta os documentos sem gravar no PostgreSQL",
    )
    args = parser.parse_args()

    mongo_uri = os.getenv("MONGODB_URI")
    if not mongo_uri:
        parser.error("defina MONGODB_URI com a URI do MongoDB.")
    database_name = os.getenv("MONGODB_DATABASE", "ImageBD")

    data = read_mongodb_data(mongo_uri, database_name)
    print(
        f"MongoDB validado: {len(data.users)} perfis Rog, "
        f"{len(data.characters)} personagens unidos e "
        f"{len(data.owners)} proprietários."
    )
    ignored_counts = [
        f"{source}: {count}"
        for source, count in data.ignored_invalid_owner_records.items()
    ]
    if ignored_counts:
        print(
            "Registros ignorados por owner fora do formato snowflake: "
            + ", ".join(ignored_counts)
        )
    if args.dry_run:
        print("Dry-run concluído; nada foi gravado no PostgreSQL.")
        return
    if not data.owners:
        print("Nenhum owner válido encontrado; nada foi gravado no PostgreSQL.")
        return

    asyncio.run(save_to_postgresql(data))
    print("Migração concluída no PostgreSQL.")


if __name__ == "__main__":
    main()
