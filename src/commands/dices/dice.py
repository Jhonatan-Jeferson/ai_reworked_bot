from random import randint

class Dice:
    """Representa um único dado com quantidade específica de lados."""

    def __init__(self, sides: int) -> None:
        if sides < 1:
            raise ValueError("O dado deve ter pelo menos 1 lado.")
        self.sides = sides
        self._last_result: int | None = None

    def roll(self) -> int:
        """Rola o dado e armazena o resultado."""
        self._last_result = randint(1, self.sides)
        return self._last_result

    @property
    def result(self) -> int | None:
        """Retorna o último resultado obtido."""
        return self._last_result


