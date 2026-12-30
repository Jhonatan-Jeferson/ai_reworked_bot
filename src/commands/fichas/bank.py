"""Conversão de valores usados pelo banco dos personagens."""

import re


def parse_currency(value: str) -> int | None:
    """Converte uma quantia em qualquer ordem, como ``3gp2pp``, para cobre."""
    normalized = re.sub(r"\s+", "", value).lower()
    pattern = re.compile(r"(\d+)(pp|gp|sp|cp)", re.IGNORECASE)
    matches = list(pattern.finditer(normalized))
    if not matches or "".join(match.group(0) for match in matches) != normalized:
        return None

    denomination_values = {"pp": 1000, "gp": 100, "sp": 10, "cp": 1}
    amount = sum(
        int(match.group(1)) * denomination_values[match.group(2).lower()]
        for match in matches
    )
    return amount if amount > 0 else None


def parse_balance(value: str | None) -> int | None:
    """Lê saldo armazenado como cobre ou como quantia com sufixos."""
    if value is None or value == "":
        return 0
    try:
        amount = int(value)
    except ValueError:
        return parse_currency(value)
    return amount if amount >= 0 else None


def format_currency(amount: int) -> str:
    """Formata peças de cobre em peças de platina, ouro, prata e cobre."""
    platinum, remainder = divmod(amount, 1000)
    gold, remainder = divmod(remainder, 100)
    silver, copper = divmod(remainder, 10)
    return f"{platinum}pp {gold}gp {silver}sp {copper}cp"


def format_transaction_receipt(
    transaction_type: str,
    amount: str,
    character_name: str,
    staff_mention: str,
) -> str:
    """Monta o comprovante público preservando a quantia informada."""
    if transaction_type == "deposito":
        operation = "Depositado"
        account_preposition = "na"
    else:
        operation = "Sacado"
        account_preposition = "da"
    return (
        f"— {operation} {amount} {account_preposition} conta de "
        f"{character_name} {staff_mention}"
    )
