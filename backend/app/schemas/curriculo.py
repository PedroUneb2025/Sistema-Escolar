from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Turno = Literal["matutino", "vespertino", "noturno", "integral"]


# ---------- Curso ----------

class CursoCreate(BaseModel):
    codigo: str = Field(max_length=20)
    nome: str = Field(max_length=120)
    grau: str = Field(max_length=50)
    id_departamento: int | None = None  # S5-12
    turno: Turno | None = None
    duracao_semestres: int | None = Field(default=None, gt=0)


class CursoUpdate(BaseModel):
    codigo: str | None = Field(default=None, max_length=20)
    nome: str | None = Field(default=None, max_length=120)
    grau: str | None = Field(default=None, max_length=50)
    id_departamento: int | None = None
    turno: Turno | None = None
    duracao_semestres: int | None = Field(default=None, gt=0)


class CursoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_curso: int
    codigo: str
    nome: str
    grau: str
    id_departamento: int | None = None
    turno: str | None = None
    duracao_semestres: int | None = None


# ---------- Disciplina ----------

# S5-05: o código (DISC0001) é gerado pelo sistema. Se o front antigo ainda enviar o campo,
# ele é ignorado, e o código nunca muda depois de criado.
class DisciplinaCreate(BaseModel):
    nome: str = Field(max_length=120)
    carga_horaria: int | None = Field(default=None, gt=0)  # horas-aula; base da frequência
    ementa: str | None = None


class DisciplinaUpdate(BaseModel):
    nome: str | None = Field(default=None, max_length=120)
    carga_horaria: int | None = Field(default=None, gt=0)
    ementa: str | None = None


class DisciplinaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_disciplina: int
    codigo: str
    nome: str
    carga_horaria: int | None
    ementa: str | None


# ---------- Matriz Curricular ----------

class MatrizCurricularCreate(BaseModel):
    id_curso: int
    versao_ano: str = Field(max_length=10)
    carga_horaria_total: int = Field(gt=0)
    ativo: bool = True


class MatrizCurricularUpdate(BaseModel):
    carga_horaria_total: int | None = Field(default=None, gt=0)
    ativo: bool | None = None


class MatrizCurricularRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_matriz: int
    id_curso: int
    versao_ano: str
    carga_horaria_total: int
    ativo: bool


# ---------- Matriz x Disciplina (associação) ----------

class MatrizDisciplinaCreate(BaseModel):
    id_disciplina: int
    semestre_ideal: int = Field(gt=0)
    carga_horaria: int = Field(gt=0)
    obrigatoria: bool = True


class MatrizDisciplinaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_matriz: int
    id_disciplina: int
    semestre_ideal: int
    carga_horaria: int
    obrigatoria: bool
    disciplina: DisciplinaRead



# ---------- Professores habilitados na disciplina (S5-08) ----------

class ProfessorHabilitadoCreate(BaseModel):
    id_professor: int


class ProfessorHabilitadoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_professor: int
    nome_completo: str
    matricula_funcional: str