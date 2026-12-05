from datetime import date

from pydantic import BaseModel, Field


class PeriodoWrite(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)  # igual ao semestre das turmas: "2026.2"
    dataInicio: date
    dataFim: date
    atual: bool = False


class PeriodoRead(BaseModel):
    id: int
    codigo: str
    dataInicio: date
    dataFim: date
    atual: bool


class OfertaWrite(BaseModel):
    idCurso: int
    idPeriodo: int


class OfertaRead(BaseModel):
    id: int
    idCurso: int
    cursoCodigo: str
    cursoNome: str
    idPeriodo: int
    periodo: str
    totalMaterias: int


class ProfessorDaOferta(BaseModel):
    idProfessor: int
    nome: str
    matriculaFuncional: str
    titulacao: str | None = None
    idDepartamento: int | None = None
    departamento: str | None = None  # sigla
    # True: é do departamento do curso. None: o curso não tem departamento definido.
    doDepartamento: bool | None = None


# ------------------------------- grade -------------------------------

class AulaDaGrade(BaseModel):
    idTurma: int
    codigo: str
    disciplina: str
    natureza: str | None = None
    semestreCurso: int | None = None
    identificador: str | None = None
    status: str
    professor: str
    sala: str
    diaSemana: str
    diaSemanaNumero: int
    horarioInicio: str
    horarioFim: str
    vagas: int
    vagasOcupadas: int
    alertas: list[str] = []  # lotação


class ChoqueDaGrade(BaseModel):
    semestreCurso: int | None = None
    identificador: str | None = None
    diaSemana: str
    horarioInicio: str  # trecho em que as duas se sobrepõem
    horarioFim: str
    bloqueia: bool  # True: obrigatória com obrigatória (não deveria existir salvo)
    materias: list[str]  # códigos das turmas envolvidas
    mensagem: str


class BuracoDaGrade(BaseModel):
    semestreCurso: int | None = None
    identificador: str | None = None
    diaSemana: str
    horarioInicio: str
    horarioFim: str
    minutos: int


class GradeRead(BaseModel):
    idOferta: int
    idCurso: int
    cursoNome: str
    periodo: str
    aulas: list[AulaDaGrade]
    choques: list[ChoqueDaGrade]
    buracos: list[BuracoDaGrade]
    # Todos os avisos em texto (choques, buracos e lotação), prontos para exibir.
    alertas: list[str]
