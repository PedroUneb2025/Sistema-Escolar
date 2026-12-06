from tests.helpers import _aluno, _headers, _professor, _turma


def test_professor_ve_o_proprio_cadastro_sem_cpf(client, db_session):
    _professor(db_session, 1)
    _professor(db_session, 2)

    resp = client.get("/professores/me", headers=_headers(client, "prof1@sga.edu"))

    assert resp.status_code == 200
    corpo = resp.json()
    assert corpo["email"] == "prof1@sga.edu"
    assert corpo["nome_completo"] == "Professor 1"
    assert "cpf" not in corpo


def test_me_so_para_professor(client, db_session):
    _aluno(db_session, 1)

    assert client.get("/professores/me", headers=_headers(client, "aluno1@sga.edu")).status_code == 403
    assert client.get("/professores/me/turmas", headers=_headers(client, "aluno1@sga.edu")).status_code == 403
    assert client.get("/professores/me").status_code == 401
    assert client.get("/professores/me/turmas").status_code == 401


def test_professor_ve_so_as_proprias_turmas(client, db_session):
    p1, p2 = _professor(db_session, 1), _professor(db_session, 2)
    _turma(db_session, p1, "T1")
    _turma(db_session, p2, "T2")

    resp = client.get("/professores/me/turmas", headers=_headers(client, "prof1@sga.edu"))

    assert resp.status_code == 200
    assert [t["codigo"] for t in resp.json()] == ["T1"]
    assert resp.json()[0]["encontros"]


def test_filtros_das_minhas_turmas(client, db_session):
    _turma(db_session, _professor(db_session, 1), "T1")
    h = _headers(client, "prof1@sga.edu")

    assert client.get("/professores/me/turmas?semestre=1900.1", headers=h).json() == []
    assert client.get("/professores/me/turmas?status=invalido", headers=h).status_code == 422
    assert len(client.get("/professores/me/turmas?status=aberta", headers=h).json()) in (0, 1)


def test_rota_me_nao_vira_id(client, db_session):
    _professor(db_session, 1)

    resp = client.get("/professores/me", headers=_headers(client, "prof1@sga.edu"))

    assert resp.status_code == 200  # se o router estivesse na ordem errada, daria 422
