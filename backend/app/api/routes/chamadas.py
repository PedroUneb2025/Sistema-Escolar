from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_perfis
from app.api.routes.notas import _eh_professor_da_turma
from app.db.session import get_db
from app.models.curriculo import Disciplina
from app.models.pessoas import Aluno
from app.models.turma import FrequenciaAula, MatriculaTurma, SituacaoMatricula, Turma
from app.models.usuario import Usuario
from app.schemas.turma import ChamadaRead, ChamadaWrite, RegistroChamadaRead
from app.services.chamada_regras import (
    AVISO_SEM_CARGA_HORARIA,
    calcular_frequencia,
    validar_data_chamada,
)
from app.services.notas_regras import exigir_permissao_turma, validar_turma_editavel
from app.services.turma_regras import RegraTurmaError

router = APIRouter(prefix="/turmas", tags=["chamada"])

# Professor da turma, secretaria e admin (professor de outra turma recebe 403).
quem_faz_chamada = Depends(require_perfis("SECRETARIA", "ADMIN", "PROFESSOR"))


def _http(erro: RegraTurmaError) -> HTTPException:
    return HTTPException(erro.status_code, erro.detail)


def _contexto(db: Session, id_turma: int, usuario: Usuario):
    """Linha da turma (professor, status, carga horária); 404 ou 403 se não puder."""
    turma = db.execute(
        select(Turma.id_turma, Turma.id_professor, Turma.status, Disciplina.carga_horaria)
        .join(Disciplina, Disciplina.id_disciplina == Turma.id_disciplina)
        .where(Turma.id_turma == id_turma)
    ).first()
    if turma is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Turma não encontrada")
    try:
        exigir_permissao_turma(
            usuario.nomes_perfis, _eh_professor_da_turma(db, usuario, turma.id_professor),
            "fazer a chamada",
        )
    except RegraTurmaError as e:
        raise _http(e)
    return turma


def _montar(db: Session, turma, data_aula: date) -> ChamadaRead:
    """Chamada de um dia: todos os alunos da turma (menos trancados) com as faltas da data."""
    alunos = db.execute(
        select(
            MatriculaTurma.id_matricula_turma,
            MatriculaTurma.id_aluno,
            MatriculaTurma.frequencia,
            Aluno.matricula,
            Aluno.nome_completo,
        )
        .join(Aluno, Aluno.id_aluno == MatriculaTurma.id_aluno)
        .where(
            MatriculaTurma.id_turma == turma.id_turma,
            MatriculaTurma.situacao != SituacaoMatricula.trancado,
        )
        .order_by(Aluno.nome_completo)
    ).all()
    do_dia = {
        f.id_matricula_turma: f
        for f in db.scalars(
            select(FrequenciaAula)
            .join(MatriculaTurma, MatriculaTurma.id_matricula_turma == FrequenciaAula.id_matricula_turma)
            .where(MatriculaTurma.id_turma == turma.id_turma, FrequenciaAula.data_aula == data_aula)
        ).all()
    }
    conteudo = next((f.conteudo_ministrado for f in do_dia.values() if f.conteudo_ministrado), None)
    return ChamadaRead(
        idTurma=turma.id_turma,
        data=data_aula,
        conteudoMinistrado=conteudo,
        cargaHoraria=turma.carga_horaria,
        aviso=None if turma.carga_horaria else AVISO_SEM_CARGA_HORARIA,
        registros=[
            RegistroChamadaRead(
                idMatriculaTurma=a.id_matricula_turma,
                idAluno=a.id_aluno,
                matricula=a.matricula,
                nome=a.nome_completo,
                faltas=do_dia[a.id_matricula_turma].quantidade_faltas if a.id_matricula_turma in do_dia else 0,
                justificativa=do_dia[a.id_matricula_turma].justificativa if a.id_matricula_turma in do_dia else None,
                frequencia=float(a.frequencia) if a.frequencia is not None else None,
            )
            for a in alunos
        ],
    )


@router.get("/{id_turma}/chamadas/{data_aula}", response_model=ChamadaRead)
def obter_chamada(
    id_turma: int,
    data_aula: date,
    usuario: Usuario = quem_faz_chamada,
    db: Session = Depends(get_db),
):
    """Lista os alunos da turma com as faltas, a justificativa e o conteúdo daquela data.

    Dia sem chamada devolve todos com 0 falta. Turma encerrada pode ser consultada.
    """
    return _montar(db, _contexto(db, id_turma, usuario), data_aula)


@router.put("/{id_turma}/chamadas/{data_aula}", response_model=ChamadaRead)
def registrar_chamada(
    id_turma: int,
    data_aula: date,
    dados: ChamadaWrite,
    usuario: Usuario = quem_faz_chamada,
    db: Session = Depends(get_db),
):
    """Registra (ou corrige) a chamada de uma data e recalcula a frequência de cada aluno.

    Repetir a data edita o que já existe, não duplica. Data futura: 422. Turma
    encerrada: 409. Frequência = 100 x (1 - faltas / carga horária da disciplina);
    sem carga horária as faltas são salvas, a frequência não é calculada e a
    resposta traz `aviso`.
    """
    turma = _contexto(db, id_turma, usuario)
    try:
        validar_turma_editavel(turma.status.value)
        validar_data_chamada(data_aula)
    except RegraTurmaError as e:
        raise _http(e)

    ids = [r.idMatriculaTurma for r in dados.registros]
    if len(ids) != len(set(ids)):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Há aluno repetido na lista de registros."
        )
    matriculas = {
        m.id_matricula_turma: m
        for m in db.scalars(
            select(MatriculaTurma).where(MatriculaTurma.id_matricula_turma.in_(ids))
        ).all()
    } if ids else {}
    for i in ids:
        m = matriculas.get(i)
        if m is None or m.id_turma != id_turma:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, f"A matrícula {i} não pertence a esta turma."
            )
        if m.situacao == SituacaoMatricula.trancado:
            raise HTTPException(
                status.HTTP_409_CONFLICT, f"A matrícula {i} está trancada e não entra na chamada."
            )

    existentes = {
        f.id_matricula_turma: f
        for f in db.scalars(
            select(FrequenciaAula).where(
                FrequenciaAula.id_matricula_turma.in_(ids), FrequenciaAula.data_aula == data_aula
            )
        ).all()
    } if ids else {}
    conteudo = dados.conteudoMinistrado
    for r in dados.registros:
        linha = existentes.get(r.idMatriculaTurma)
        if linha is None:
            linha = FrequenciaAula(id_matricula_turma=r.idMatriculaTurma, data_aula=data_aula)
            db.add(linha)
        linha.quantidade_faltas = r.faltas
        linha.justificativa = r.justificativa
        if conteudo is not None:
            linha.conteudo_ministrado = conteudo
    if conteudo is not None:
        # O conteúdo é da aula, igual para todos: também vale para quem não veio nesta lista.
        outras = select(FrequenciaAula).join(
            MatriculaTurma, MatriculaTurma.id_matricula_turma == FrequenciaAula.id_matricula_turma
        ).where(MatriculaTurma.id_turma == id_turma, FrequenciaAula.data_aula == data_aula)
        if ids:
            outras = outras.where(FrequenciaAula.id_matricula_turma.not_in(ids))
        for f in db.scalars(outras).all():
            f.conteudo_ministrado = conteudo
    db.flush()  # a sessão não tem autoflush: sem isto a soma abaixo não enxerga as faltas novas

    if turma.carga_horaria:
        faltas = dict(
            db.execute(
                select(FrequenciaAula.id_matricula_turma, func.sum(FrequenciaAula.quantidade_faltas))
                .where(FrequenciaAula.id_matricula_turma.in_(ids))
                .group_by(FrequenciaAula.id_matricula_turma)
            ).all()
        )
        for i in ids:
            matriculas[i].frequencia = calcular_frequencia(int(faltas.get(i) or 0), turma.carga_horaria)
    db.commit()
    return _montar(db, turma, data_aula)
