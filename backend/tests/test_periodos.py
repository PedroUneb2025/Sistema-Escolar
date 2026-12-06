from datetime import date

from app.services.periodo import semestre_vigente
from tests.helpers import _headers


def test_primeiro_semestre_vai_de_janeiro_a_junho():
    assert semestre_vigente(date(2027, 1, 1)) == "2027.1"
    assert semestre_vigente(date(2027, 6, 30)) == "2027.1"


def test_segundo_semestre_vai_de_julho_a_dezembro():
    assert semestre_vigente(date(2026, 7, 1)) == "2026.2"
    assert semestre_vigente(date(2026, 12, 31)) == "2026.2"


def test_rota_devolve_o_semestre_do_dia(client, usuario_ativo, monkeypatch):
    monkeypatch.setattr("app.api.routes.periodos._hoje", lambda: date(2026, 12, 5))

    resp = client.get("/periodos/atual", headers=_headers(client, "teste@sga.edu"))

    assert resp.status_code == 200
    assert resp.json() == {"codigo": "2026.2", "origem": "calendario"}


def test_rota_exige_login(client):
    assert client.get("/periodos/atual").status_code == 401

def _periodo(db, codigo, atual):
    from app.models.oferta import PeriodoLetivo

    db.add(PeriodoLetivo(codigo=codigo, data_inicio=date(2027, 2, 1), data_fim=date(2027, 6, 30), atual=atual))
    db.commit()


def test_rota_devolve_o_periodo_marcado_como_atual(client, usuario_ativo, db_session, monkeypatch):
    monkeypatch.setattr("app.api.routes.periodos._hoje", lambda: date(2026, 12, 5))
    _periodo(db_session, "2027.1", atual=True)

    resp = client.get("/periodos/atual", headers=_headers(client, "teste@sga.edu"))

    assert resp.status_code == 200
    assert resp.json() == {"codigo": "2027.1", "origem": "periodo_letivo"}


def test_periodo_cadastrado_mas_nao_marcado_cai_no_calendario(client, usuario_ativo, db_session, monkeypatch):
    monkeypatch.setattr("app.api.routes.periodos._hoje", lambda: date(2026, 12, 5))
    _periodo(db_session, "2027.1", atual=False)

    resp = client.get("/periodos/atual", headers=_headers(client, "teste@sga.edu"))

    assert resp.json() == {"codigo": "2026.2", "origem": "calendario"}
