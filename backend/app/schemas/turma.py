from datetime import date, datetime

from pydantic import BaseModel, Field


class EncontroWrite(BaseModel):
    """Um encontro semanal: dia (por extenso), horário HH:MM e sala."""

    diaSemana: str  # "Segunda-feira"
    horarioInicio: str  # HH:MM
    horarioFim: str  # HH:MM
    idSala: int


class EncontroRead(BaseModel):
    id: int
    diaSemana: str
    diaSemanaNumero: int  # 1 (segunda) a 6 (sábado)
    horarioInicio: str
    horarioFim: str
    idSala: int
    sala: str


class TurmaWrite(BaseModel):
    """Corpo de POST/PUT /turmas.

    Dois jeitos de informar o horário (o antigo continua valendo):
    - `encontros`: lista com um ou mais encontros (dia, início, fim, sala);
    - `diaSemana`/`horarioInicio`/`horarioFim`/`idSala`: um encontro só (contrato antigo).
    Com `idOferta`, a matéria entra na grade do curso e o período vem da oferta.
    """

    codigo: str = Field(min_length=1, max_length=20)
    idDisciplina: int
    idProfessor: int
    vagas: int
    # Sem oferta o semestre é obrigatório; com oferta ele vem do período (se vier, tem que bater).
    semestre: str | None = Field(default=None, min_length=1, max_length=10)
    # Omitido: "aberta" no contrato antigo e "planejada" quando há oferta.
    status: str | None = None
    idOferta: int | None = None
    semestreCurso: int | None = Field(default=None, ge=1)
    identificador: str | None = Field(default=None, max_length=30)  # a "turma" do grupo: "A", "B"
    natureza: str | None = None  # "obrigatoria" | "optativa"
    encontros: list[EncontroWrite] | None = None
    # --- contrato antigo (um encontro) ---
    idSala: int | None = None
    diaSemana: str | None = None
    horarioInicio: str | None = None
    horarioFim: str | None = None


class TurmaRead(BaseModel):
    id: str  # o tipo Turma do front exige string
    codigo: str
    disciplina: str
    professor: str
    semestre: str
    # Campos do 1º encontro (contrato antigo). Nulos enquanto a matéria não tem encontro.
    diaSemana: str | None = None
    horarioInicio: str | None = None
    horarioFim: str | None = None
    sala: str | None = None
    vagas: int
    vagasOcupadas: int
    status: str
    idDisciplina: int
    idProfessor: int
    idSala: int | None = None
    idOferta: int | None = None
    semestreCurso: int | None = None
    identificador: str | None = None
    natureza: str | None = None
    cargaHoraria: int | None = None
    encontros: list[EncontroRead] = []
    # Avisos que não impedem salvar (choque com optativa, sala pequena, lotação).
    alertas: list[str] = []


class EncontrosAdd(BaseModel):
    """Corpo de POST /turmas/{id}/encontros: um ou mais encontros a acrescentar."""

    encontros: list[EncontroWrite] = Field(min_length=1)


class StatusUpdate(BaseModel):
    status: str


class VagasRead(BaseModel):
    vagasTotais: int
    vagasOcupadas: int
    vagasDisponiveis: int


class NotaFrequenciaUpdate(BaseModel):
    """PATCH de nota/frequência de uma matrícula.

    Informe nota_1 e/ou nota_2 (a nota_final vira a média das lançadas) OU o
    contrato antigo nota_final; os dois juntos não. A frequência pode vir à parte.
    """

    nota_1: float | None = None
    nota_2: float | None = None
    nota_3: float | None = None
    nota_final: float | None = None
    frequencia: float | None = None


class MatriculaNotasRead(BaseModel):
    id_matricula_turma: int
    id_turma: int
    id_aluno: int
    situacao: str
    nota_1: float | None = None
    nota_2: float | None = None
    nota_3: float | None = None
    nota_final: float | None
    frequencia: float | None
    # O que a regra de aprovação indica hoje; quem grava é o encerramento da turma.
    situacao_prevista: str | None = None


class ResumoTurmaRead(BaseModel):
    idTurma: int
    totalAlunos: int
    mediaNotas: float | None
    frequenciaMedia: float | None
    contagemPorSituacao: dict[str, int]
    # Dos alunos ainda cursando: aprovado / reprovado_nota / reprovado_falta / indefinida.
    situacaoPrevista: dict[str, int] = {}


# ------------------------------ chamada ------------------------------

class RegistroChamadaWrite(BaseModel):
    idMatriculaTurma: int
    faltas: int = Field(default=0, ge=0)
    justificativa: str | None = Field(default=None, max_length=255)


class ChamadaWrite(BaseModel):
    conteudoMinistrado: str | None = None
    registros: list[RegistroChamadaWrite]


class RegistroChamadaRead(BaseModel):
    idMatriculaTurma: int
    idAluno: int
    matricula: str
    nome: str
    faltas: int
    justificativa: str | None = None
    frequencia: float | None = None  # frequência acumulada do aluno na turma


class ChamadaRead(BaseModel):
    idTurma: int
    data: date
    conteudoMinistrado: str | None = None
    cargaHoraria: int | None = None
    # Preenchido quando a disciplina não tem carga horária (a tela deve mostrar).
    aviso: str | None = None
    registros: list[RegistroChamadaRead]


# ---------------------------- encerramento ----------------------------

class ResultadoMatricula(BaseModel):
    idMatriculaTurma: int
    idAluno: int
    situacao: str
    notaFinal: float | None
    frequencia: float | None


class EncerramentoRead(BaseModel):
    idTurma: int
    status: str
    encerradaPor: str  # e-mail de quem encerrou
    encerradaEm: datetime  # UTC
    contagem: dict[str, int]
    matriculas: list[ResultadoMatricula]
