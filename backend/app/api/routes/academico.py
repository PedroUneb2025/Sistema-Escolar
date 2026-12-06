from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_perfis
from app.api.routes.matriculas import minhas_matriculas
from app.db.session import get_db
from app.models.curriculo import Disciplina
from app.models.pessoas import Aluno
from app.models.turma import DiaSemana, FrequenciaAula, MatriculaTurma, Turma
from app.models.usuario import Usuario
from app.schemas.academico import FaltaPorData, FaltasMatriculaRead, HorarioAula, ItemConsultaAcademica

router = APIRouter(prefix="/academico", tags=["academico"])

DIAS = {
    DiaSemana.SEG: ("Segunda-feira", 1),
    DiaSemana.TER: ("Terça-feira", 2),
    DiaSemana.QUA: ("Quarta-feira", 3),
    DiaSemana.QUI: ("Quinta-feira", 4),
    DiaSemana.SEX: ("Sexta-feira", 5),
    DiaSemana.SAB: ("Sábado", 6),
}


@router.get("/minhas-turmas", response_model=list[ItemConsultaAcademica])
def minhas_turmas(
    usuario: Usuario = Depends(require_perfis("ALUNO")),
    db: Session = Depends(get_db),
):
    """Painel unificado do aluno (disciplinas, notas e horários).

    Mesmos dados de GET /matriculas/minhas, no formato que o painel do front
    já consome (camelCase, dia da semana por extenso e horário HH:MM).
    """
    itens = []
    for m in minhas_matriculas(usuario=usuario, db=db):
        salas = list(dict.fromkeys(e.sala_codigo for e in m.encontros))
        itens.append(
            ItemConsultaAcademica(
                idMatricula=m.id_matricula_turma,
                codigoTurma=m.codigo_turma,
                disciplinaCodigo=m.disciplina_codigo,
                disciplinaNome=m.disciplina_nome,
                professorNome=m.professor_nome,
                semestre=m.semestre_letivo,
                sala=", ".join(salas),
                nota1=m.nota_1,
                nota2=m.nota_2,
                nota3=m.nota_3,
                notaFinal=m.nota_final,
                frequencia=m.frequencia,
                situacao=m.situacao,
                situacaoPrevista=m.situacao_prevista,
                # Todos os encontros da turma, não só o primeiro.
                horarios=[
                    HorarioAula(
                        diaSemana=DIAS[e.dia_semana][0],
                        diaSemanaNumero=DIAS[e.dia_semana][1],
                        horarioInicio=e.hora_inicio.strftime("%H:%M"),
                        horarioFim=e.hora_fim.strftime("%H:%M"),
                        sala=e.sala_codigo,
                        codigoTurma=m.codigo_turma,
                    )
                    for e in m.encontros
                ],
            )
        )
    return itens


@router.get("/minhas-turmas/{id_matricula}/faltas", response_model=FaltasMatriculaRead)
def minhas_faltas(
    id_matricula: int,
    usuario: Usuario = Depends(require_perfis("ALUNO")),
    db: Session = Depends(get_db),
):
    """Faltas do aluno logado numa matéria, por data (só as datas com falta, da mais antiga à mais nova).

    Matrícula de outro aluno responde 404, igual a uma que não existe.
    """
    id_aluno = db.scalar(select(Aluno.id_aluno).where(Aluno.id_usuario == usuario.id_usuario))
    linha = db.execute(
        select(
            MatriculaTurma.id_matricula_turma,
            MatriculaTurma.frequencia,
            Turma.codigo_turma,
            Disciplina.nome.label("disciplina_nome"),
            Disciplina.carga_horaria,
        )
        .join(Turma, Turma.id_turma == MatriculaTurma.id_turma)
        .join(Disciplina, Disciplina.id_disciplina == Turma.id_disciplina)
        .where(MatriculaTurma.id_matricula_turma == id_matricula, MatriculaTurma.id_aluno == id_aluno)
    ).first()
    if linha is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Matrícula não encontrada")
    registros = db.scalars(
        select(FrequenciaAula)
        .where(FrequenciaAula.id_matricula_turma == id_matricula, FrequenciaAula.quantidade_faltas > 0)
        .order_by(FrequenciaAula.data_aula)
    ).all()
    return FaltasMatriculaRead(
        idMatricula=id_matricula,
        codigoTurma=linha.codigo_turma,
        disciplinaNome=linha.disciplina_nome,
        cargaHoraria=linha.carga_horaria,
        totalFaltas=sum(r.quantidade_faltas for r in registros),
        frequencia=float(linha.frequencia) if linha.frequencia is not None else None,
        faltas=[
            FaltaPorData(data=r.data_aula, faltas=r.quantidade_faltas, justificativa=r.justificativa)
            for r in registros
        ],
    )
