# Importar todos os models aqui garante que o Alembic (autogenerate) os
# enxergue via Base.metadata, mesmo sem uso direto neste arquivo.
from app.models.associations import perfil_permissao, usuario_perfil  # noqa: F401
from app.models.auditoria import LogAuditoria  # noqa: F401
from app.models.curriculo import Curso, Departamento, Disciplina, MatrizCurricular, MatrizDisciplina  # noqa: F401
from app.models.oferta import OfertaCurso, PeriodoLetivo  # noqa: F401
from app.models.pessoas import Aluno, Professor  # noqa: F401
from app.models.prerequisito import DisciplinaPrerequisito  # noqa: F401
from app.models.rbac import Perfil, Permissao  # noqa: F401
from app.models.sala import Sala  # noqa: F401
from app.models.turma import (  # noqa: F401
    DiaSemana,
    FrequenciaAula,
    MatriculaTurma,
    SituacaoMatricula,
    Turma,
    TurmaHorario,
)
from app.models.usuario import StatusUsuario, Usuario  # noqa: F401
from app.models.professor_disciplina import ProfessorDisciplina  # noqa: F401
from app.models.redefinicao_senha import RedefinicaoSenha  # noqa: F401
from app.models.sequencia import Sequencia  # noqa: F401
