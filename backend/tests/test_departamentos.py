from tests.helpers import _aluno, _headers, _professor, _usuario


def _sec(client, db):
    _usuario(db, "sec@sga.edu", "SECRETARIA")
    return _headers(client, "sec@sga.edu")


def _depto(client, h, nome="Departamento de Educação", sigla="DEDC"):
    return client.post("/departamentos", json={"nome": nome, "sigla": sigla}, headers=h)


def _curso(client, h, **extra):
    corpo = {"codigo": "ADS", "nome": "Análise de Sistemas", "grau": "Bacharelado"}
    corpo.update(extra)
    return client.post("/cursos", json=corpo, headers=h)


def test_cria_lista_e_obtem_departamento(client, db_session):
    h = _sec(client, db_session)

    criado = _depto(client, h)
    assert criado.status_code == 201
    i = criado.json()["id_departamento"]

    assert [d["sigla"] for d in client.get("/departamentos", headers=h).json()] == ["DEDC"]
    assert client.get(f"/departamentos/{i}", headers=h).json()["nome"] == "Departamento de Educação"
    assert client.get("/departamentos?busca=educ", headers=h).json()[0]["id_departamento"] == i
    assert client.get("/departamentos?busca=zzz", headers=h).json() == []
    assert client.get("/departamentos/999", headers=h).status_code == 404


def test_aluno_le_mas_nao_escreve_departamento(client, db_session):
    h = _sec(client, db_session)
    i = _depto(client, h).json()["id_departamento"]
    _aluno(db_session, 1)
    ha = _headers(client, "aluno1@sga.edu")

    assert client.get("/departamentos", headers=ha).status_code == 200
    assert _depto(client, ha, "Outro", "OUT").status_code == 403
    assert client.put(f"/departamentos/{i}", json={"nome": "X", "sigla": "X"}, headers=ha).status_code == 403
    assert client.delete(f"/departamentos/{i}", headers=ha).status_code == 403
    assert client.get("/departamentos").status_code == 401


def test_nome_e_sigla_nao_se_repetem(client, db_session):
    h = _sec(client, db_session)
    _depto(client, h)

    assert _depto(client, h, nome="Departamento de Educação", sigla="NOVA").status_code == 409
    assert _depto(client, h, nome="Outro nome", sigla="dedc").status_code == 409  # sem diferenciar maiúsculas


def test_validacoes_do_departamento(client, db_session):
    h = _sec(client, db_session)

    assert _depto(client, h, nome="   ", sigla="X").status_code == 422
    assert _depto(client, h, nome="Ok", sigla="").status_code == 422
    assert _depto(client, h, nome="N" * 121, sigla="X").status_code == 422
    assert _depto(client, h, nome="Ok", sigla="S" * 21).status_code == 422


def test_editar_departamento(client, db_session):
    h = _sec(client, db_session)
    a = _depto(client, h).json()["id_departamento"]
    _depto(client, h, "Ciências Exatas", "DCET")

    ok = client.put(f"/departamentos/{a}", json={"nome": "Educação", "sigla": "DEDC"}, headers=h)  # mantém a própria sigla
    dup = client.put(f"/departamentos/{a}", json={"nome": "Ciências Exatas", "sigla": "XX"}, headers=h)

    assert ok.status_code == 200 and ok.json()["nome"] == "Educação"
    assert dup.status_code == 409
    assert client.put("/departamentos/999", json={"nome": "A", "sigla": "B"}, headers=h).status_code == 404


def test_excluir_departamento_livre_e_em_uso(client, db_session):
    h = _sec(client, db_session)
    livre = _depto(client, h, "Livre", "LIV").json()["id_departamento"]
    usado = _depto(client, h).json()["id_departamento"]
    assert _curso(client, h, id_departamento=usado).status_code == 201

    assert client.delete(f"/departamentos/{livre}", headers=h).status_code == 204
    assert client.get(f"/departamentos/{livre}", headers=h).status_code == 404
    em_uso = client.delete(f"/departamentos/{usado}", headers=h)
    assert em_uso.status_code == 409 and "1 curso" in em_uso.json()["detail"]
    assert client.delete("/departamentos/999", headers=h).status_code == 404


def test_curso_com_departamento_turno_e_duracao(client, db_session):
    h = _sec(client, db_session)
    d = _depto(client, h).json()["id_departamento"]

    resp = _curso(client, h, id_departamento=d, turno="noturno", duracao_semestres=8)

    assert resp.status_code == 201
    corpo = resp.json()
    assert (corpo["id_departamento"], corpo["turno"], corpo["duracao_semestres"]) == (d, "noturno", 8)
    assert client.get(f"/cursos/{corpo['id_curso']}", headers=h).json()["turno"] == "noturno"


def test_curso_sem_os_campos_novos_continua_valendo(client, db_session):
    h = _sec(client, db_session)

    corpo = _curso(client, h).json()

    assert corpo["id_departamento"] is None and corpo["turno"] is None and corpo["duracao_semestres"] is None


def test_curso_valida_departamento_turno_e_duracao(client, db_session):
    h = _sec(client, db_session)

    assert _curso(client, h, id_departamento=999).status_code == 404
    assert _curso(client, h, turno="madrugada").status_code == 422
    assert _curso(client, h, duracao_semestres=0).status_code == 422


def test_editar_curso_muda_so_o_que_foi_enviado(client, db_session):
    h = _sec(client, db_session)
    d = _depto(client, h).json()["id_departamento"]
    i = _curso(client, h, turno="matutino", duracao_semestres=6).json()["id_curso"]

    resp = client.put(f"/cursos/{i}", json={"id_departamento": d}, headers=h)

    assert resp.status_code == 200
    assert (resp.json()["id_departamento"], resp.json()["turno"], resp.json()["duracao_semestres"]) == (d, "matutino", 6)
    assert client.put(f"/cursos/{i}", json={"id_departamento": 999}, headers=h).status_code == 404
    tirou = client.put(f"/cursos/{i}", json={"id_departamento": None}, headers=h)
    assert tirou.status_code == 200 and tirou.json()["id_departamento"] is None


def test_professor_com_departamento(client, db_session):
    h = _sec(client, db_session)
    d = _depto(client, h).json()["id_departamento"]
    p = _professor(db_session, 1).id_professor

    resp = client.patch(f"/professores/{p}", json={"id_departamento": d}, headers=h)

    assert resp.status_code == 200 and resp.json()["id_departamento"] == d
    assert client.get(f"/professores/{p}", headers=h).json()["id_departamento"] == d
    assert client.get("/professores", headers=h).json()[0]["id_departamento"] == d
    assert client.patch(f"/professores/{p}", json={"id_departamento": 999}, headers=h).status_code == 404
    # o departamento está em uso: não dá para excluir
    assert client.delete(f"/departamentos/{d}", headers=h).status_code == 409


def test_put_de_professor_sem_o_campo_nao_apaga_o_departamento(client, db_session):
    h = _sec(client, db_session)
    d = _depto(client, h).json()["id_departamento"]
    p = _professor(db_session, 1).id_professor
    client.patch(f"/professores/{p}", json={"id_departamento": d}, headers=h)
    det = client.get(f"/professores/{p}", headers=h).json()
    corpo = {k: det[k] for k in ("email", "matricula_funcional", "nome_completo", "cpf", "titulacao")}

    resp = client.put(f"/professores/{p}", json=corpo, headers=h)

    assert resp.status_code == 200 and resp.json()["id_departamento"] == d
    limpou = client.put(f"/professores/{p}", json={**corpo, "id_departamento": None}, headers=h)
    assert limpou.json()["id_departamento"] is None
