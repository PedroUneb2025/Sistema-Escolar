from datetime import date

from pydantic import BaseModel

from app.models.turma import SituacaoMatricula

# Os nomes dos campos estão em camelCase DE PROPÓSITO: este é o contrato que o
# painel de consulta do front já usa (src/types/consultaAcademica.ts).


class HorarioAula(BaseModel):
    diaSemana: str            # "Segunda-feira"
    diaSemanaNumero: int      # 1 (segunda) a 6 (sábado)
    horarioInicio: str        # "08:00"
    horarioFim: str           # "10:00"
    sala: str
    codigoTurma: str


class ItemConsultaAcademica(BaseModel):
    idMatricula: int
    codigoTurma: str
    disciplinaCodigo: str
    disciplinaNome: str
    professorNome: str
    semestre: str
    sala: str  # salas dos encontros (separadas por vírgula quando há mais de uma)
    nota1: float | None = None
    nota2: float | None = None
    nota3: float | None = None
    notaFinal: float | None = None
    frequencia: float | None = None
    situacao: SituacaoMatricula
    # Aprovado / reprovado_nota / reprovado_falta, pela regra de aprovação (só enquanto cursando).
    situacaoPrevista: str | None = None
    # Um item por encontro semanal da turma.
    horarios: list[HorarioAula]


class FaltaPorData(BaseModel):
    data: date
    faltas: int
    justificativa: str | None = None


class FaltasMatriculaRead(BaseModel):
    """S5-11: as faltas do aluno numa matéria, data a data (só as datas com falta)."""

    idMatricula: int
    codigoTurma: str
    disciplinaNome: str
    cargaHoraria: int | None = None
    totalFaltas: int
    frequencia: float | None = None
    faltas: list[FaltaPorData]
