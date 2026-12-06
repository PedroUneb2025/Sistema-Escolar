from tests.helpers import _headers, _usuario


def _sec(client, db):
    _usuario(db, "sec@sga.edu", "SECRETARIA")
    _usuario(db, "semente@sga.edu", "PROFESSOR")  # garante que o perfil PROFESSOR existe no banco de teste
    return _headers(client, "sec@sga.edu")


def _corpo(email="novo@sga.edu", cpf="12345678909", **extra):
    corpo = {"email": email, "senha": "senha1234", "nome_completo": "Professora Nova", "cpf": cpf}
    corpo.update(extra)
    return corpo


def test_cadastro_do_professor_com_departamento(client, db_session):
    h = _sec(client, db_session)
    d = client.post("/departamentos", json={"nome": "Educação", "sigla": "DEDC"}, headers=h).json()["id_departamento"]

    resp = client.post("/usuarios/professores", json=_corpo(id_departamento=d), headers=h)

    assert resp.status_code == 201
    detalhe = client.get(f"/professores/{resp.json()['id_professor']}", headers=h).json()
    assert detalhe["id_departamento"] == d


def test_cadastro_sem_departamento_continua_funcionando(client, db_session):
    h = _sec(client, db_session)

    resp = client.post("/usuarios/professores", json=_corpo(), headers=h)

    assert resp.status_code == 201
    assert client.get(f"/professores/{resp.json()['id_professor']}", headers=h).json()["id_departamento"] is None


def test_departamento_inexistente_retorna_404_e_nao_cria_conta(client, db_session):
    h = _sec(client, db_session)

    assert client.post("/usuarios/professores", json=_corpo(id_departamento=999), headers=h).status_code == 404
    # a conta não foi criada: o mesmo e-mail e CPF ainda estão livres
    assert client.post("/usuarios/professores", json=_corpo(), headers=h).status_code == 201
