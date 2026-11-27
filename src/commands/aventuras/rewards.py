"""Geradores de recompensas de missões e caçadas."""

from random import choice, randint

from core.logger import get_logger



def generate_adventure_loot(rank: str, adventure_type: str) -> str | None:
    """Gera a recompensa em ouro (e possível item) para missão ou caçada."""
    rank_gold_tables: dict[str, dict[str, tuple[int, int, int]]] = {
        "missao": {
            "membro": (210, 0, 190),
            "batedor": (600, 0, 400),
            "capitao": (1200, 0, 600),
            "comandante": (2050, 0, 700),
            "general": (3000, 0, 1000),
        },
        "cacada": {
            "membro": (85, 0, 70),
            "batedor": (240, 0, 160),
            "capitao": (480, 0, 240),
            "comandante": (820, 0, 280),
            "general": (1200, 0, 400),
        },
    }
    table = rank_gold_tables.get(adventure_type.lower())
    if table is None:
        return None
    gold_range = table.get(rank.lower())
    if gold_range is None:
        return None
    base, min_extra, max_extra = gold_range
    gold_amount = base + randint(min_extra, max_extra)
    reward = f"{gold_amount} Peças de ouro"
    return reward


def format_adventure_reward(reward: str, is_reroll: bool = False) -> str:
    """Formata a mensagem narrativa de recompensa para rolagem inicial ou re-rolagem."""
    if is_reroll:
        initial = (
            "*- Hmm, deixe-me conferir os bolsos outra vez...*\n",
            "*- Reabrindo o cofre... veremos se há algo diferente.*\n",
        )
        middle = (
            f"> {reward}\n*- Aqui está a nova oferta.*\n",
            f"> {reward}\n*- Contando as moedas novamente... é isso.*\n",
        )
        final = ("",)
    else:
        initial = (
            "*- Vamos ver quanto podemos pagar...*\n",
            "*- Vamos ver o quanto o contratante deixou...*\n",
            "*- Veremos o quanto receberão...*\n",
        )
        middle = (
            f"> {reward}\n*- Somente.*\n",
            f"> {reward}\n*- É, isto é tudo que tem aqui.*\n",
            f"> {reward}\n*- Não é de todo mal.*\n",
        )
        final = (
            "*- Faça bom uso.*",
            "*- Use Sabiamente!*",
            '*- Minha vó sempre dizia... "Cavalo dado não se olha os dentes"*',
        )

    return choice(initial) + choice(middle) + choice(final)


def generate_loot_reward(
    rank: str,
    adventure_type: str,
    user_id: int,
    is_reroll: bool = False,
) -> str | None:
    """Gera e formata a recompensa de uma missão ou caçada."""
    reward = generate_adventure_loot(rank, adventure_type)
    if reward is None:
        return None
    action = "regenerated" if is_reroll else "generated"
    _logger = get_logger("commands.Rewards")
    _logger.info(f"{user_id} {action} a {rank} {adventure_type} reward in value {reward}")
    return format_adventure_reward(reward, is_reroll=is_reroll)
