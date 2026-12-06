from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_perfis
from app.db.session import get_db
from app.models.auditoria import LogAuditoria
from app.models.pessoas import Aluno, Professor
from app.models.turma import MatriculaTurma, SituacaoMatricula, StatusTurma, Turma
from app.models.usuario import Usuario
from app.schemas.turma import (
    EncerramentoRead,
    MatriculaNotasRead,
    NotaFrequenciaUpdate,
    ResultadoMatricula,
    ResumoTurmaRead,
)
from app.services.notas_regras import (
    calcular_media,
    exigir_permissao_nota,
    exigir_permissao_turma,
    matriculas_pendentes,
    resumo_turma,
    situacao_sugerida,
    validar_matricula_editavel,
    validar_nota_frequencia,
    validar_notas,
    validar_turma_editavel,
)
from app.services.turma_regras import RegraTurmaError

router = APIRouter(prefix="/turmas", tags=["notas"])

PERFIS_GESTORES = {"SECRETARIA", "ADMIN"}
CAMPOS_DE_NOTA = {"nota_1", "nota_2", "nota_3", "nota_final", "frequencia"}


def _http(erro: RegraTurmaError) -> HTTPException:
    return HTTPException(erro.status_code, erro.detail)


def _turma_ou_404(db: Session, id_turma: int):
    """(id_professor, status) da turma, sem carregar os relacionamentos."""
    linha = db.execute(
        select(Turma.id_professor, Turma.status).where(Turma.id_turma == id_turma)
    ).first()
    if linha is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Turma não encontrada")
    return linha


def _eh_professor_da_turma(db: Session, usuario: Usuario, id_professor_turma: int) -> bool:
    # Mesmo padrão de alunos_da_turma (relatorios.py).
    id_professor = db.scalar(
        select(Professor.id_professor).where(Professor.id_usuario == usuario.id_usuario)
    )
    return id_professor is not None and id_professor == id_professor_turma


def _num(valor) -> float | None:
    return float(valor) if valor is not None else None


def _notas_read(matricula: MatriculaTurma) -> MatriculaNotasRead:
    nota_final, frequencia = _num(matricula.nota_final), _num(matricula.frequencia)
    return MatriculaNotasRead(
        id_matricula_turma=matricula.id_matricula_turma,
        id_turma=matricula.id_turma,
        id_aluno=matricula.id_aluno,
        situacao=matricula.situacao.value,
        nota_1=_num(matricula.nota_1),
        nota_2=_num(matricula.nota_2),
        nota_3=_num(matricula.nota_3),
        nota_final=nota_final,
        frequencia=frequencia,
        # Só enquanto o aluno está cursando; depois vale a situação gravada.
        situacao_prevista=(
            situacao_sugerida(nota_final, frequencia)
            if matricula.situacao == SituacaoMatricula.matriculado else None
        ),
    )


@router.patch("/{id_turma}/matriculas/{id_matricula_turma}", response_model=MatriculaNotasRead)
def lancar_nota_e_frequencia(
    id_turma: int,
    id_matricula_turma: int,
    dados: NotaFrequenciaUpdate,
    usuario: Usuario = Depends(require_perfis("SECRETARIA", "ADMIN", "PROFESSOR")),
    db: Session = Depends(get_db),
):
    """Lança nota 1 e/ou nota 2 (0 a 10) e/ou frequência (0 a 100) de uma matrícula.

    A nota final é a média das notas lançadas. O contrato antigo (nota_final
    direto) continua valendo, mas não junto com nota_1/nota_2. Não grava a
    situação: quem faz isso é POST /turmas/{id}/encerrar.

    Quem pode: professor dono da turma, SECRETARIA e ADMIN. Turma encerrada: 409.
    """
    id_professor_turma, status_turma = _turma_ou_404(db, id_turma)
    try:
        exigir_permissao_nota(
            usuario.nomes_perfis, _eh_professor_da_turma(db, usuario, id_professor_turma)
        )
    except RegraTurmaError as e:
        raise _http(e)

    enviados = dados.model_fields_set & CAMPOS_DE_NOTA
    if not enviados:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Informe nota_1, nota_2, nota_3 e/ou frequencia.",
        )
    if enviados & {"nota_1", "nota_2", "nota_3"} and "nota_final" in enviados:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Informe nota_1/nota_2 (a nota final é a média) ou nota_final, não os dois.",
        )

    matricula = db.get(MatriculaTurma, id_matricula_turma)
    if matricula is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Matrícula não encontrada nesta turma.")
    try:
        validar_notas(dados.nota_1, dados.nota_2, dados.nota_3)
        validar_nota_frequencia(dados.nota_final, dados.frequencia)
        validar_matricula_editavel(matricula.id_turma, id_turma, matricula.situacao.value)
        validar_turma_editavel(status_turma.value)
    except RegraTurmaError as e:
        raise _http(e)

    if "nota_1" in enviados:
        matricula.nota_1 = dados.nota_1
    if "nota_2" in enviados:
        matricula.nota_2 = dados.nota_2
    if "nota_3" in enviados:
        matricula.nota_3 = dados.nota_3
    if enviados & {"nota_1", "nota_2", "nota_3"}:
        matricula.nota_final = calcular_media(_num(matricula.nota_1), _num(matricula.nota_2), _num(matricula.nota_3))
    if "nota_final" in enviados:
        matricula.nota_final = dados.nota_final
    if "frequencia" in enviados:
        matricula.frequencia = dados.frequencia
    db.commit()
    db.refresh(matricula)
    return _notas_read(matricula)


@router.get("/{id_turma}/resumo", response_model=ResumoTurmaRead)
def resumo_da_turma(
    id_turma: int,
    usuario: Usuario = Depends(require_perfis("SECRETARIA", "ADMIN", "PROFESSOR")),
    db: Session = Depends(get_db),
):
    """Total de alunos, média das notas, frequência média, contagem por situação
    e situação prevista de quem ainda está cursando.

    Secretaria/Admin veem qualquer turma; professor só vê as próprias.
    """
    id_professor_turma, _ = _turma_ou_404(db, id_turma)
    if not (set(usuario.nomes_perfis) & PERFIS_GESTORES):
        if not _eh_professor_da_turma(db, usuario, id_professor_turma):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "Você só pode consultar as suas próprias turmas"
            )

    linhas = db.execute(
        select(MatriculaTurma.nota_final, MatriculaTurma.frequencia, MatriculaTurma.situacao).where(
            MatriculaTurma.id_turma == id_turma
        )
    ).all()
    resumo = resumo_turma(
        {
            "nota_final": _num(l.nota_final),
            "frequencia": _num(l.frequencia),
            "situacao": l.situacao.value,
        }
        for l in linhas
    )
    contagem = {s.value: 0 for s in SituacaoMatricula}
    contagem.update(resumo["contagemPorSituacao"])
    return ResumoTurmaRead(
        idTurma=id_turma,
        totalAlunos=resumo["totalAlunos"],
        mediaNotas=resumo["mediaNotas"],
        frequenciaMedia=resumo["frequenciaMedia"],
        contagemPorSituacao=contagem,
        situacaoPrevista=resumo["situacaoPrevista"],
    )


@router.post("/{id_turma}/encerrar", response_model=EncerramentoRead)
def encerrar_turma(
    id_turma: int,
    usuario: Usuario = Depends(require_perfis("SECRETARIA", "ADMIN", "PROFESSOR")),
    db: Session = Depends(get_db),
):
    """Encerra a turma ao fim do semestre e grava a situação de cada aluno.

    Para cada matrícula em curso: aprovado (média >= 7,0 e frequência >= 75%),
    reprovado por falta (frequência abaixo; vale mesmo se a nota também falhar)
    ou reprovado por nota. Depois disso a turma fica "encerrada" e chamada e
    notas deixam de ser editáveis (409). Fica registrado no log de auditoria quem
    encerrou e quando.

    Só encerra turma em andamento, e só se todo aluno em curso tiver nota final e
    frequência (senão 409 listando quem falta). Professor dono, SECRETARIA e ADMIN.
    """
    # Trava a turma: dois cliques simultâneos não apuram duas vezes.
    travada = db.execute(
        select(Turma.id_turma, Turma.id_professor, Turma.status, Turma.codigo_turma)
        .where(Turma.id_turma == id_turma)
        .with_for_update()
    ).first()
    if travada is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Turma não encontrada")
    try:
        exigir_permissao_turma(
            usuario.nomes_perfis, _eh_professor_da_turma(db, usuario, travada.id_professor), "encerrar"
        )
    except RegraTurmaError as e:
        raise _http(e)
    if travada.status != StatusTurma.em_andamento:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Só é possível encerrar uma turma em andamento (situação da turma: {travada.status.value}).",
        )

    linhas = db.execute(
        select(MatriculaTurma, Aluno.nome_completo)
        .join(Aluno, Aluno.id_aluno == MatriculaTurma.id_aluno)
        .where(MatriculaTurma.id_turma == id_turma)
        .order_by(Aluno.nome_completo)
    ).all()
    pendentes = matriculas_pendentes(
        {
            "id": m.id_matricula_turma,
            "nome": nome,
            "nota_final": _num(m.nota_final),
            "frequencia": _num(m.frequencia),
            "situacao": m.situacao.value,
        }
        for m, nome in linhas
    )
    if pendentes:
        nomes = ", ".join(p["nome"] for p in pendentes)
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Não é possível encerrar: {len(pendentes)} aluno(s) sem nota final ou frequência "
            f"lançada: {nomes}.",
        )

    contagem = {"aprovado": 0, "reprovado_nota": 0, "reprovado_falta": 0}
    for matricula, _ in linhas:
        if matricula.situacao != SituacaoMatricula.matriculado:
            continue  # trancado (ou já apurado) não muda
        nova = situacao_sugerida(_num(matricula.nota_final), _num(matricula.frequencia))
        matricula.situacao = SituacaoMatricula(nova)
        contagem[nova] += 1

    turma = db.get(Turma, id_turma)
    turma.status = StatusTurma.encerrada
    log = LogAuditoria(
        id_usuario=usuario.id_usuario,
        acao="turma.encerrar",
        entidade="turma",
        id_entidade=id_turma,
        detalhes={"codigo_turma": travada.codigo_turma, "encerrada_por": usuario.email, **contagem},
    )
    db.add(log)
    db.commit()
    db.refresh(log)

    return EncerramentoRead(
        idTurma=id_turma,
        status=StatusTurma.encerrada.value,
        encerradaPor=usuario.email,
        encerradaEm=log.criado_em,
        contagem=contagem,
        matriculas=[
            ResultadoMatricula(
                idMatriculaTurma=m.id_matricula_turma,
                idAluno=m.id_aluno,
                situacao=m.situacao.value,
                notaFinal=_num(m.nota_final),
                frequencia=_num(m.frequencia),
            )
            for m, _ in linhas
        ],
    )
