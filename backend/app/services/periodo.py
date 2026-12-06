from datetime import date


def semestre_vigente(hoje: date | None = None) -> str:
    """Janeiro a junho = AAAA.1; julho a dezembro = AAAA.2."""
    hoje = hoje or date.today()
    return f"{hoje.year}.{1 if hoje.month <= 6 else 2}"