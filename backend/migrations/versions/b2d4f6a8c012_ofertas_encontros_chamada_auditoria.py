"""ofertas, vários encontros por turma, notas 1/2, chamada e auditoria

Alinha o banco ao db_schema_dba.sql:
- departamento, periodo_letivo, oferta_curso;
- curso.id_departamento/turno/duracao_semestres, disciplina.carga_horaria,
  professor.id_departamento, aluno.id_curso;
- turma: id_oferta, semestre_curso, identificador, natureza e os 5 status
  (planejada, aberta, em andamento, encerrada, cancelada);
- turma_horario: dia/horário/sala saem de `turma` e viram uma lista de encontros.
  Os horários que já existem são COPIADOS antes de as colunas antigas serem
  apagadas, então as turmas antigas continuam com o mesmo dia, hora e sala;
- matricula_turma.nota_1 e nota_2; frequencia_aula; log_auditoria.

Status antigo "fechada" vira "em andamento" (matrícula fechada, aulas rolando).

IDEMPOTENTE: cada passo confere se a tabela/coluna já existe, porque o DBA pode
ter aplicado parte do db_schema_dba.sql à mão. Se ele aplicou TUDO, rode
`alembic stamp head` em vez de `alembic upgrade head`. FAÇA BACKUP antes.

Revision ID: b2d4f6a8c012
Revises: a1c3d5e7f901
Create Date: 2026-12-05 21:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b2d4f6a8c012"
down_revision: Union[str, Sequence[str], None] = "d527bfbdd8a4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DIAS = ("SEG", "TER", "QUA", "QUI", "SEX", "SAB")
STATUS_NOVOS = ("planejada", "aberta", "em andamento", "encerrada", "cancelada")


def _insp():
    # Inspector novo a cada consulta: o cache dele não enxerga o DDL recém-feito.
    return sa.inspect(op.get_bind())


def _tem_tabela(tabela: str) -> bool:
    return _insp().has_table(tabela)


def _tem_coluna(tabela: str, coluna: str) -> bool:
    return coluna in {c["name"] for c in _insp().get_columns(tabela)}


def _tem_indice(tabela: str, nome: str) -> bool:
    return nome in {i["name"] for i in _insp().get_indexes(tabela)}


def _add_coluna(tabela: str, coluna: sa.Column) -> None:
    if not _tem_coluna(tabela, coluna.name):
        op.add_column(tabela, coluna)


def _eh_mysql() -> bool:
    return op.get_bind().dialect.name == "mysql"


def upgrade() -> None:
    # ---------- tabelas novas de estrutura ----------
    if not _tem_tabela("departamento"):
        op.create_table(
            "departamento",
            sa.Column("id_departamento", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("nome", sa.String(120), nullable=False),
            sa.Column("sigla", sa.String(20), nullable=False),
            sa.UniqueConstraint("nome"),
            sa.UniqueConstraint("sigla"),
        )
    if not _tem_tabela("periodo_letivo"):
        op.create_table(
            "periodo_letivo",
            sa.Column("id_periodo", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("codigo", sa.String(20), nullable=False),
            sa.Column("data_inicio", sa.Date(), nullable=False),
            sa.Column("data_fim", sa.Date(), nullable=False),
            sa.Column("atual", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.UniqueConstraint("codigo"),
        )
    if not _tem_tabela("oferta_curso"):
        op.create_table(
            "oferta_curso",
            sa.Column("id_oferta", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("id_curso", sa.Integer(), sa.ForeignKey("curso.id_curso"), nullable=False),
            sa.Column("id_periodo", sa.Integer(), sa.ForeignKey("periodo_letivo.id_periodo"), nullable=False),
            sa.UniqueConstraint("id_curso", "id_periodo", name="uk_oferta_curso_periodo"),
        )

    # ---------- colunas novas em tabelas existentes ----------
    if not _tem_coluna("curso", "id_departamento"):
        op.add_column("curso", sa.Column("id_departamento", sa.Integer(), nullable=True))
        op.create_foreign_key("fk_curso_departamento", "curso", "departamento",
                              ["id_departamento"], ["id_departamento"])
    _add_coluna("curso", sa.Column(
        "turno", sa.Enum("matutino", "vespertino", "noturno", "integral", name="turno_curso"), nullable=True))
    _add_coluna("curso", sa.Column("duracao_semestres", sa.Integer(), nullable=True))
    _add_coluna("disciplina", sa.Column("carga_horaria", sa.Integer(), nullable=True))
    if not _tem_coluna("professor", "id_departamento"):
        op.add_column("professor", sa.Column("id_departamento", sa.Integer(), nullable=True))
        op.create_foreign_key("fk_professor_departamento", "professor", "departamento",
                              ["id_departamento"], ["id_departamento"])
    if not _tem_coluna("aluno", "id_curso"):
        op.add_column("aluno", sa.Column("id_curso", sa.Integer(), nullable=True))
        op.create_foreign_key("fk_aluno_curso", "aluno", "curso", ["id_curso"], ["id_curso"])

    if not _tem_coluna("turma", "id_oferta"):
        op.add_column("turma", sa.Column("id_oferta", sa.Integer(), nullable=True))
        op.create_foreign_key("fk_turma_oferta", "turma", "oferta_curso", ["id_oferta"], ["id_oferta"])
    _add_coluna("turma", sa.Column("semestre_curso", sa.Integer(), nullable=True))
    _add_coluna("turma", sa.Column("identificador", sa.String(30), nullable=True))
    _add_coluna("turma", sa.Column(
        "natureza", sa.Enum("obrigatoria", "optativa", name="naturezaturma"), nullable=True))

    _add_coluna("matricula_turma", sa.Column("nota_1", sa.Numeric(4, 2), nullable=True))
    _add_coluna("matricula_turma", sa.Column("nota_2", sa.Numeric(4, 2), nullable=True))

    # ---------- turma_horario (vários encontros) ----------
    if not _tem_tabela("turma_horario"):
        op.create_table(
            "turma_horario",
            sa.Column("id_turma_horario", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("id_turma", sa.Integer(), sa.ForeignKey("turma.id_turma", ondelete="CASCADE"), nullable=False),
            sa.Column("id_sala", sa.Integer(), sa.ForeignKey("sala.id_sala"), nullable=False),
            sa.Column("dia_semana", sa.Enum(*DIAS, name="diasemana"), nullable=False),
            sa.Column("hora_inicio", sa.Time(), nullable=False),
            sa.Column("hora_fim", sa.Time(), nullable=False),
        )
    if not _tem_indice("turma_horario", "idx_th_sala_dia_horario"):
        op.create_index("idx_th_sala_dia_horario", "turma_horario",
                        ["id_sala", "dia_semana", "hora_inicio", "hora_fim"])
    if not _tem_indice("turma_horario", "idx_th_turma"):
        op.create_index("idx_th_turma", "turma_horario", ["id_turma"])

    # Copia o horário de cada turma antiga (só as que ainda não têm encontro).
    if _tem_coluna("turma", "id_sala"):
        op.execute(
            "INSERT INTO turma_horario (id_turma, id_sala, dia_semana, hora_inicio, hora_fim) "
            "SELECT t.id_turma, t.id_sala, t.dia_semana, t.hora_inicio, t.hora_fim FROM turma t "
            "WHERE t.id_sala IS NOT NULL AND NOT EXISTS "
            "(SELECT 1 FROM turma_horario th WHERE th.id_turma = t.id_turma)"
        )

    # ---------- status: 3 valores antigos -> 5 novos ----------
    if _eh_mysql():
        # Alarga primeiro (aceita antigos e novos), converte e só então estreita.
        op.execute(
            "ALTER TABLE turma MODIFY status "
            "ENUM('aberta','fechada','cancelada','planejada','em andamento','encerrada') "
            "NOT NULL DEFAULT 'planejada'"
        )
    op.execute("UPDATE turma SET status = 'em andamento' WHERE status = 'fechada'")
    if _eh_mysql():
        lista = ",".join(f"'{s}'" for s in STATUS_NOVOS)
        op.execute(f"ALTER TABLE turma MODIFY status ENUM({lista}) NOT NULL DEFAULT 'planejada'")

    # ---------- apaga o horário/sala antigos da turma (já copiados) ----------
    if _tem_coluna("turma", "id_sala"):
        for fk in _insp().get_foreign_keys("turma"):
            if "id_sala" in fk["constrained_columns"] and fk.get("name"):
                op.drop_constraint(fk["name"], "turma", type_="foreignkey")
        if _tem_indice("turma", "idx_turma_periodo_sala"):
            op.drop_index("idx_turma_periodo_sala", table_name="turma")
        for coluna in ("id_sala", "dia_semana", "hora_inicio", "hora_fim"):
            if _tem_coluna("turma", coluna):
                op.drop_column("turma", coluna)

    # ---------- chamada e auditoria ----------
    if not _tem_tabela("frequencia_aula"):
        op.create_table(
            "frequencia_aula",
            sa.Column("id_frequencia", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("id_matricula_turma", sa.Integer(),
                      sa.ForeignKey("matricula_turma.id_matricula_turma", ondelete="CASCADE"), nullable=False),
            sa.Column("data_aula", sa.Date(), nullable=False),
            sa.Column("quantidade_faltas", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("conteudo_ministrado", sa.Text(), nullable=True),
            sa.Column("justificativa", sa.String(255), nullable=True),
            sa.UniqueConstraint("id_matricula_turma", "data_aula", name="uk_frequencia_matricula_data"),
            sa.CheckConstraint("quantidade_faltas >= 0", name="chk_faltas_nao_negativas"),
        )
    if not _tem_indice("frequencia_aula", "idx_frequencia_matricula_data"):
        op.create_index("idx_frequencia_matricula_data", "frequencia_aula",
                        ["id_matricula_turma", "data_aula", "quantidade_faltas"])

    if not _tem_tabela("log_auditoria"):
        op.create_table(
            "log_auditoria",
            sa.Column("id_log", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("id_usuario", sa.Integer(), sa.ForeignKey("usuario.id_usuario", ondelete="SET NULL"),
                      nullable=True),
            sa.Column("acao", sa.String(80), nullable=False),
            sa.Column("entidade", sa.String(80), nullable=False),
            sa.Column("id_entidade", sa.Integer(), nullable=True),
            sa.Column("detalhes", sa.JSON(), nullable=True),
            sa.Column("criado_em", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
    if not _tem_indice("log_auditoria", "idx_auditoria_entidade"):
        op.create_index("idx_auditoria_entidade", "log_auditoria", ["entidade", "id_entidade"])
    if not _tem_indice("log_auditoria", "idx_auditoria_usuario"):
        op.create_index("idx_auditoria_usuario", "log_auditoria", ["id_usuario", "criado_em"])


def downgrade() -> None:
    """Volta ao desenho antigo, SEM perder as turmas, mas com perdas conhecidas:

    - só o 1º encontro de cada turma volta para dentro de `turma` (os demais somem);
    - turma sem encontro fica com sala/dia/hora nulos (o desenho antigo exigia valor);
    - status voltam para aberta/fechada/cancelada (planejada->aberta,
      em andamento e encerrada->fechada);
    - notas 1/2, chamada e log de auditoria são apagados.
    """
    op.add_column("turma", sa.Column("id_sala", sa.Integer(), nullable=True))
    op.add_column("turma", sa.Column("dia_semana", sa.Enum(*DIAS, name="diasemana"), nullable=True))
    op.add_column("turma", sa.Column("hora_inicio", sa.Time(), nullable=True))
    op.add_column("turma", sa.Column("hora_fim", sa.Time(), nullable=True))
    if _eh_mysql():
        op.execute(
            "UPDATE turma t JOIN turma_horario th ON th.id_turma_horario = "
            "(SELECT MIN(x.id_turma_horario) FROM turma_horario x WHERE x.id_turma = t.id_turma) "
            "SET t.id_sala = th.id_sala, t.dia_semana = th.dia_semana, "
            "t.hora_inicio = th.hora_inicio, t.hora_fim = th.hora_fim"
        )
    op.create_foreign_key("fk_turma_sala", "turma", "sala", ["id_sala"], ["id_sala"])
    op.create_index("idx_turma_periodo_sala", "turma",
                    ["semestre_letivo", "dia_semana", "id_sala", "hora_inicio", "hora_fim"])

    if _eh_mysql():
        op.execute(
            "ALTER TABLE turma MODIFY status "
            "ENUM('aberta','fechada','cancelada','planejada','em andamento','encerrada') "
            "NOT NULL DEFAULT 'aberta'"
        )
    op.execute("UPDATE turma SET status = 'aberta' WHERE status = 'planejada'")
    op.execute("UPDATE turma SET status = 'fechada' WHERE status IN ('em andamento', 'encerrada')")
    if _eh_mysql():
        op.execute("ALTER TABLE turma MODIFY status ENUM('aberta','fechada','cancelada') "
                   "NOT NULL DEFAULT 'aberta'")

    op.drop_table("log_auditoria")
    op.drop_table("frequencia_aula")
    op.drop_table("turma_horario")
    op.drop_column("matricula_turma", "nota_2")
    op.drop_column("matricula_turma", "nota_1")
    op.drop_constraint("fk_turma_oferta", "turma", type_="foreignkey")
    for coluna in ("natureza", "identificador", "semestre_curso", "id_oferta"):
        op.drop_column("turma", coluna)
    op.drop_constraint("fk_aluno_curso", "aluno", type_="foreignkey")
    op.drop_column("aluno", "id_curso")
    op.drop_constraint("fk_professor_departamento", "professor", type_="foreignkey")
    op.drop_column("professor", "id_departamento")
    op.drop_column("disciplina", "carga_horaria")
    op.drop_column("curso", "duracao_semestres")
    op.drop_column("curso", "turno")
    op.drop_constraint("fk_curso_departamento", "curso", type_="foreignkey")
    op.drop_column("curso", "id_departamento")
    op.drop_table("oferta_curso")
    op.drop_table("periodo_letivo")
    op.drop_table("departamento")
