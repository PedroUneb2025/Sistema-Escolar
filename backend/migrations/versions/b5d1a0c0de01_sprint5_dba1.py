"""sprint 5 DBA-1: sequencia, redefinicao_senha, professor_disciplina e colunas novas

Aplica so a parte da DBA-1 do migration.sql do DBA. A parte da DBA-2 (departamento,
periodo, oferta, turma_horario, auditoria e a mudanca da tabela turma) fica de fora de
proposito: ela apaga colunas da turma que o codigo atual ainda usa.

Cada passo confere antes se o objeto ja existe, entao a migration pode rodar em um banco
criado pelo db_schema_dba.sql (que ja tem tudo) e pode ser repetida sem erro.

Revision ID: b5d1a0c0de01
Revises: a1c3d5e7f901
Create Date: 2026-12-04
"""
import sqlalchemy as sa
from alembic import op

revision = "b5d1a0c0de01"
down_revision = "a1c3d5e7f901"
branch_labels = None
depends_on = None


def _tabelas() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _colunas(tabela: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(tabela)}


def upgrade() -> None:
    tabelas = _tabelas()

    if "sequencia" not in tabelas:
        op.create_table(
            "sequencia",
            sa.Column("tipo", sa.String(50), nullable=False),
            sa.Column("ano", sa.Integer(), autoincrement=False, nullable=False),
            sa.Column("ultimo", sa.Integer(), nullable=False, server_default="0"),
            sa.PrimaryKeyConstraint("tipo", "ano"),
        )

    if "redefinicao_senha" not in tabelas:
        op.create_table(
            "redefinicao_senha",
            sa.Column("id_redefinicao", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("id_usuario", sa.Integer(), nullable=False),
            sa.Column("token_hash", sa.CHAR(64), nullable=False),
            sa.Column("expira_em", sa.DateTime(), nullable=False),
            sa.Column("usado_em", sa.DateTime(), nullable=True),
            sa.Column("criado_em", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
            sa.ForeignKeyConstraint(
                ["id_usuario"], ["usuario.id_usuario"], name="fk_rs_usuario", ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("id_redefinicao"),
        )
        op.create_index("idx_redefinicao_token_hash", "redefinicao_senha", ["token_hash"])

    if "professor_disciplina" not in tabelas:
        op.create_table(
            "professor_disciplina",
            sa.Column("id_professor", sa.Integer(), nullable=False),
            sa.Column("id_disciplina", sa.Integer(), nullable=False),
            sa.ForeignKeyConstraint(
                ["id_professor"], ["professor.id_professor"], name="fk_pd_professor", ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(
                ["id_disciplina"], ["disciplina.id_disciplina"], name="fk_pd_disciplina", ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("id_professor", "id_disciplina"),
        )

    if "id_curso" not in _colunas("aluno"):
        op.add_column("aluno", sa.Column("id_curso", sa.Integer(), nullable=True))
        op.create_foreign_key("fk_aluno_curso", "aluno", "curso", ["id_curso"], ["id_curso"])

    if "carga_horaria" not in _colunas("disciplina"):
        op.add_column("disciplina", sa.Column("carga_horaria", sa.Integer(), nullable=True))

    colunas_matricula = _colunas("matricula_turma")
    if "nota_1" not in colunas_matricula:
        op.add_column("matricula_turma", sa.Column("nota_1", sa.Numeric(4, 2), nullable=True))
    if "nota_2" not in colunas_matricula:
        op.add_column("matricula_turma", sa.Column("nota_2", sa.Numeric(4, 2), nullable=True))


def downgrade() -> None:
    colunas_matricula = _colunas("matricula_turma")
    if "nota_2" in colunas_matricula:
        op.drop_column("matricula_turma", "nota_2")
    if "nota_1" in colunas_matricula:
        op.drop_column("matricula_turma", "nota_1")

    if "carga_horaria" in _colunas("disciplina"):
        op.drop_column("disciplina", "carga_horaria")

    if "id_curso" in _colunas("aluno"):
        op.drop_constraint("fk_aluno_curso", "aluno", type_="foreignkey")
        op.drop_column("aluno", "id_curso")

    tabelas = _tabelas()
    if "professor_disciplina" in tabelas:
        op.drop_table("professor_disciplina")
    if "redefinicao_senha" in tabelas:
        op.drop_table("redefinicao_senha")
    if "sequencia" in tabelas:
        op.drop_table("sequencia")

