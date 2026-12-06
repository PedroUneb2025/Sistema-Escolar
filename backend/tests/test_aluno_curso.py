import pytest

from app.models.curriculo import Curso
from app.models.rbac import Perfil
from app.models.usuario import Usuario
from tests.helpers import _aluno, _headers, _usuario

NOVO_ALUNO = {
    "email": "curso.aluno@uneb.br",
    "senha": "Senha@123",
    "nome_completo": "Maria da Silva",
    "cpf": "123.456.789-09",
    "data_nascimento": "2001-05-20",
}


@pytest.fixture()
def perfil_aluno(db_session):
    """O cadastro exige o perfil ALUNO no banco (em produção quem cria é o seed)."""
    if db_session.query(Perfil).filter_by(nome="ALUNO").first() is None:
        db_session.add(Perfil(nome="ALUNO"))
        db_session.commit()


def _secretaria(db, client):
    _usuario(db, "sec@sga.edu", "SECRETARIA")
    return _headers(client, "sec@sga.edu")


def _curso(db, codigo="ADS"):
    curso = Curso(codigo=codigo, nome=f"Curso {codigo}", grau="Tecnólogo")
    db.add(curso)
    db.commit()
    db.refresh(curso)
    return curso


def _corpo(aluno, **extra):
    return {
        "matricula": aluno.matricula,
        "nome_completo": aluno.nome_completo,
        "cpf": aluno.cpf,
        "data_nascimento": "2000-01-01",
        **extra,
    }


def test_cadastro_com_curso_grava_e_devolve_no_detalhe(client, db_session, perfil_aluno):
    h = _secretaria(db_session, client)
    curso = _curso(db_session)

    resp = client.post("/usuarios/alunos", json={**NOVO_ALUNO, "id_curso": curso.id_curso}, headers=h)

    assert resp.status_code == 201
    detalhe = client.get(f"/alunos/{resp.json()['id_aluno']}", headers=h).json()
    assert detalhe["id_curso"] == curso.id_curso


def test_cadastro_sem_curso_continua_funcionando(client, db_session, perfil_aluno):
    h = _secretaria(db_session, client)

    resp = client.post("/usuarios/alunos", json=NOVO_ALUNO, headers=h)

    assert resp.status_code == 201
    assert client.get(f"/alunos/{resp.json()['id_aluno']}", headers=h).json()["id_curso"] is None


def test_cadastro_com_curso_inexistente_retorna_404_e_nao_cria_conta(client, db_session, perfil_aluno):
    h = _secretaria(db_session, client)

    resp = client.post("/usuarios/alunos", json={**NOVO_ALUNO, "id_curso": 9999}, headers=h)

    assert resp.status_code == 404
    assert db_session.query(Usuario).filter_by(email="curso.aluno@uneb.br").count() == 0


def test_aluno_antigo_sem_curso_continua_abrindo(client, db_session):
    h = _secretaria(db_session, client)
    aluno = _aluno(db_session, 1)

    resp = client.get(f"/alunos/{aluno.id_aluno}", headers=h)

    assert resp.status_code == 200
    assert resp.json()["id_curso"] is None


def test_edicao_define_o_curso(client, db_session):
    h = _secretaria(db_session, client)
    aluno = _aluno(db_session, 1)
    curso = _curso(db_session)

    resp = client.put(f"/alunos/{aluno.id_aluno}", json=_corpo(aluno, id_curso=curso.id_curso), headers=h)

    assert resp.status_code == 200
    assert resp.json()["id_curso"] == curso.id_curso


def test_edicao_sem_o_campo_nao_mexe_no_curso(client, db_session):
    h = _secretaria(db_session, client)
    aluno = _aluno(db_session, 1)
    curso = _curso(db_session)
    aluno.id_curso = curso.id_curso
    db_session.commit()

    resp = client.put(f"/alunos/{aluno.id_aluno}", json=_corpo(aluno, telefone="71988887777"), headers=h)

    assert resp.status_code == 200
    assert resp.json()["id_curso"] == curso.id_curso


def test_edicao_com_null_tira_o_curso(client, db_session):
    h = _secretaria(db_session, client)
    aluno = _aluno(db_session, 1)
    curso = _curso(db_session)
    aluno.id_curso = curso.id_curso
    db_session.commit()

    resp = client.put(f"/alunos/{aluno.id_aluno}", json=_corpo(aluno, id_curso=None), headers=h)

    assert resp.status_code == 200
    assert resp.json()["id_curso"] is None


def test_edicao_com_curso_inexistente_retorna_404_e_nao_muda_nada(client, db_session):
    h = _secretaria(db_session, client)
    aluno = _aluno(db_session, 1)

    resp = client.put(
        f"/alunos/{aluno.id_aluno}", json=_corpo(aluno, nome_completo="Outro Nome", id_curso=9999), headers=h
    )

    assert resp.status_code == 404
    assert client.get(f"/alunos/{aluno.id_aluno}", headers=h).json()["nome_completo"] == "Aluno 1"


def test_aluno_ve_o_proprio_curso(client, db_session):
    aluno = _aluno(db_session, 1)
    curso = _curso(db_session)
    aluno.id_curso = curso.id_curso
    db_session.commit()

    resp = client.get("/alunos/me", headers=_headers(client, "aluno1@sga.edu"))

    assert resp.status_code == 200
    assert resp.json()["id_curso"] == curso.id_curso


def test_lista_de_alunos_filtra_por_curso(client, db_session):
    h = _secretaria(db_session, client)
    a1, a2 = _aluno(db_session, 1), _aluno(db_session, 2)
    curso = _curso(db_session)
    a1.id_curso = curso.id_curso
    db_session.commit()

    todos = client.get("/relatorios/alunos", headers=h).json()
    so_do_curso = client.get(f"/relatorios/alunos?id_curso={curso.id_curso}", headers=h).json()

    assert {a["id_aluno"] for a in todos} == {a1.id_aluno, a2.id_aluno}
    assert [a["id_aluno"] for a in so_do_curso] == [a1.id_aluno]
    assert so_do_curso[0]["id_curso"] == curso.id_curso