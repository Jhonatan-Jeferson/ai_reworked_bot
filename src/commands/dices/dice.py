import re
from random import randint


class Dice:
    def __init__(self, sides: int):
        self.sides = sides
        self._last_result = None

    def roll(self) -> int:
        self._last_result = randint(1, self.sides)
        return self._last_result

    @property
    def result(self):
        return self._last_result


def starts_with_dice(content: str) -> bool:
    return bool(re.match(r"^\d*d\d+(?=\s|[+-]|$)", content, re.IGNORECASE))


def roll_expression(content: str) -> tuple[str, str, str] | None:
    match = re.match(
        r"^(\d*d\d+(?:\s*[+-]\s*(?:\d*d\d+|\d+))*)(?:\s+(.*))?$",
        content.strip(),
        re.IGNORECASE | re.DOTALL,
    )
    if not match: return None
    raw_expr, title = match.group(1), (match.group(2) or "").strip()
    rolls_display: list[str] = []
    terms: list[tuple[str, int]] = []
    d20_rolls: list[int] | None = None
    d20_idx: int | None = None
    for i, (op, val) in enumerate(re.findall(r"([+-]?)\s*(\d+d\d+|d\d+|\d+)", raw_expr, re.IGNORECASE)):
        if "d" in val.lower():
            qtd_s, sides_s = val.lower().split("d")
            qtd, sides = int(qtd_s or 1), int(sides_s)
            rolls = [Dice(sides).roll() for _ in range(qtd)]
            rolls_display.append(f"{qtd}d{sides} ⇒ {rolls}")
            if sides == 20 and d20_rolls is None:
                d20_rolls, d20_idx = rolls, i
            terms.append((op, sum(rolls)))
        else: terms.append((op, int(val)))
    lines: list[str] = []
    for idx, r in enumerate(d20_rolls or [None], 1):
        step = [(op, r if r is not None and i == d20_idx else v) for i, (op, v) in enumerate(terms)]
        expr_str = " ".join(str(v) if i == 0 else f"{op} {v}" for i, (op, v) in enumerate(step))
        total = sum(-v if op == "-" else v for op, v in step)
        label = f"Resultado final {idx}" if r is not None else "Resultado final"
        lines.append(f"{expr_str}\n🎲 {label} → `{total}`")
    return title, raw_expr, "  ".join(rolls_display) + "\n\n" + "\n".join(lines)
