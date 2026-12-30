"""Utilitários de conexão com o banco de dados PostgreSQL."""

import os
import ssl
from pathlib import Path

import asyncpg


def get_chain() -> ssl.SSLContext:
    """Cria o contexto TLS usando o certificado configurado no projeto.

    :return: Contexto TLS com o certificado e a chave carregados.
    :rtype: ssl.SSLContext
    :raises OSError: Se o certificado não puder ser localizado ou carregado.
    :raises ssl.SSLError: Se o certificado ou a chave forem inválidos.
    """
    cert_path: Path = Path.cwd() / "src" / "database" / "certs" / "certificate.pem"
    context: ssl.SSLContext = ssl.create_default_context(capath=cert_path)
    context.load_cert_chain(certfile=cert_path, keyfile=cert_path)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


async def get_database_connection() -> asyncpg.Connection:
    """Abre e retorna uma conexão PostgreSQL.

    O chamador é responsável por manter e fechar a conexão.

    :return: Conexão ativa com o banco de dados.
    :rtype: asyncpg.Connection
    :raises asyncpg.PostgresError: Se não for possível conectar ao banco.
    :raises OSError: Se houver falha ao carregar o certificado TLS.
    """
    port_value: str | None = os.getenv("DATABASE_PORT")
    port: int | None = int(port_value) if port_value else None
    connection: asyncpg.Connection = await asyncpg.connect(
        host=os.getenv("DATABASE_HOST"),
        port=port,
        database=os.getenv("DATABASE_NAME"),
        password=os.getenv("DATABASE_PASSWORD"),
        user=os.getenv('DATABASE_USER'),
        ssl=get_chain(),
    )
    return connection


async def get_database_pool() -> asyncpg.Pool:
    """Cria um pool que mantém no máximo uma conexão PostgreSQL."""
    port_value: str | None = os.getenv("DATABASE_PORT")
    port: int | None = int(port_value) if port_value else None
    return await asyncpg.create_pool(
        host=os.getenv("DATABASE_HOST"),
        port=port,
        database=os.getenv("DATABASE_NAME"),
        password=os.getenv("DATABASE_PASSWORD"),
        user=os.getenv("DATABASE_USER"),
        ssl=get_chain(),
        min_size=0,
        max_size=1,
        max_inactive_connection_lifetime=300,
    )
