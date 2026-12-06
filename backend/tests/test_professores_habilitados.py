from tests.helpers import _aluno, _disciplina, _headers, _professor, _usuario


def _coordenacao(db, client):
    _usuario(db, "coord@sga.edu", "COORDENACAO")
    return _headers(client, "coord@sga.edu")


def _url(disciplina, professor=None):
    base = f"/disciplinas/{disciplina.id_disciplina}/professores"
    return base if professor is None else f"{base}/{professor.id_professor}"


def test_habilita_e_lista_professores_da_disciplina(client, db_session):
    h = _coordenacao(db_session, client)
    disc = _disciplina(db_session, "MAT01")
    p1, p2 = _professor(db_session, 1), _professor(db_session, 2)

    r1 = client.post(_url(disc), json={"id_professor": p1.id_professor}, headers=h)
    r2 = client.post(_url(disc), json={"id_professor": p2.id_professor}, headers=h)

    assert r1.status_code == r2.status_code == 201
    assert r1.json()["id_professor"] == p1.id_professor
    assert r1.json()["nome_completo"] == "Professor 1"
    lista = client.get(_url(disc), headers=h).json()
    assert [p["id_professor"] for p in lista] == [p1.id_professor, p2.id_professor]


def test_professor_duplicado_retorna_409(client, db_session):
    h = _coordenacao(db_session, client)
    disc = _disciplina(db_session, "MAT01")
    prof = _professor(db_session, 1)
    client.post(_url(disc), json={"id_professor": prof.id_professor}, headers=h)

    resp = client.post(_url(disc), json={"id_professor": prof.id_professor}, headers=h)

    assert resp.status_code == 409


def test_professor_inexistente_retorna_404(client, db_session):
    h = _coordenacao(db_session, client)
    disc = _disciplina(db_session, "MAT01")

    assert client.post(_url(disc), json={"id_professor": 9999}, headers=h).status_code == 404


def test_disciplina_inexistente_retorna_404(client, db_session):
    h = _coordenacao(db_session, client)
    prof = _professor(db_session, 1)

    assert client.get("/disciplinas/9999/professores", headers=h).status_code == 404
    resp = client.post("/disciplinas/9999/professores", json={"id_professor": prof.id_professor}, headers=h)
    assert resp.status_code == 404


def test_remove_o_professor_da_disciplina(client, db_session):
    h = _coordenacao(db_session, client)
    disc = _disciplina(db_session, "MAT01")
    prof = _professor(db_session, 1)
    client.post(_url(disc), json={"id_professor": prof.id_professor}, headers=h)

    assert client.delete(_url(disc, prof), headers=h).status_code == 204

    assert client.get(_url(disc), headers=h).json() == []
    assert client.delete(_url(disc, prof), headers=h).status_code == 404


def test_habilitacao_de_uma_disciplina_nao_vaza_para_outra(client, db_session):
    h = _coordenacao(db_session, client)
    d1, d2 = _disciplina(db_session, "MAT01"), _disciplina(db_session, "FIS01")
    prof = _professor(db_session, 1)
    client.post(_url(d1), json={"id_professor": prof.id_professor}, headers=h)

    assert client.get(_url(d2), headers=h).json() == []


def test_aluno_ve_mas_nao_altera(client, db_session):
    disc = _disciplina(db_session, "MAT01")
    prof = _professor(db_session, 1)
    _aluno(db_session, 1)
    h = _headers(client, "aluno1@sga.edu")

    assert client.get(_url(disc), headers=h).status_code == 200
    assert client.post(_url(disc), json={"id_professor": prof.id_professor}, headers=h).status_code == 403
    assert client.delete(_url(disc, prof), headers=h).status_code == 403


def test_sem_token_retorna_401(client, db_session):
    disc = _disciplina(db_session, "MAT01")

    assert client.get(_url(disc)).status_code == 401