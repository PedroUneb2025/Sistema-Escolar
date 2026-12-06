"""Regras da chamada (frequência por aula), sem banco nem FastAPI.

Frequência do aluno = 100 x (1 - faltas / carga horária da disciplina).
Sem carga horária cadastrada não há como calcular: a frequência fica como está
e a resposta traz um aviso para a tela mostrar.
"""
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from app.services.notas_regras import arredondar
from app.services.turma_regras import RegraTurmaError

AVISO_SEM_CARGA_HORARIA = (
    "A disciplina não tem carga horária cadastrada: as faltas foram salvas, "
    "mas a frequência não pôde ser calculada."
)

# Horário de Brasília (UTC-3, sem horário de verão desde 2019). Offset fixo em
# vez de zoneinfo para não depender de tzdata na imagem do Docker.
_BRASILIA = timezone(timedelta(hours=-3))


def hoje_brasilia() -> date:
    return datetime.now(_BRASILIA).date()


def validar_data_chamada(data_aula: date, hoje: Optional[date] = None) -> None:
    """Chamada de aula que ainda não aconteceu não existe (422)."""
    if data_aula > (hoje or hoje_brasilia()):
        raise RegraTurmaError("Não é possível registrar chamada em data futura.", 422)


def calcular_frequencia(total_faltas: int, carga_horaria: Optional[int]) -> Optional[float]:
    """Percentual de presença (0 a 100, duas casas) ou None sem carga horária."""
    if not carga_horaria or carga_horaria <= 0:
        return None
    bruta = 100 * (1 - total_faltas / carga_horaria)
    return arredondar(min(100.0, max(0.0, bruta)))
