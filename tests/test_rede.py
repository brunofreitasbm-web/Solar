import pytest

from solar import db, desktop, rede


@pytest.fixture(autouse=True)
def banco(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "CAMINHO_DB", tmp_path / "solar.db")
    monkeypatch.delenv("SOLAR_REDE", raising=False)


def test_acesso_nasce_desligado_e_liga():
    assert rede.ativa() is False
    rede.definir_ativa(True)
    assert rede.ativa() is True


def test_codigo_e_estavel_ate_ser_trocado():
    antigo = rede.codigo()
    assert rede.codigo() == antigo and len(antigo) == rede.TAMANHO_CODIGO
    assert rede.trocar_codigo() != antigo
    assert rede.codigo_confere(antigo) is False


def test_codigo_aceita_minusculas_e_espacos():
    assert rede.codigo_confere(f" {rede.codigo().lower()} ")


@pytest.mark.parametrize("ip,host,esperado", [
    (None, "127.0.0.1:8501", True),
    ("::1", "localhost:8501", True),
    (None, "[::1]:8501", True),
    ("192.168.0.20", "192.168.0.10:8501", False),
    ("192.168.0.20", "127.0.0.1:8501", False),  # Host forjado por outro aparelho
    (None, "solar.exemplo.com", False),          # túnel rodando no próprio PC
    (None, "", False),
])
def test_so_o_proprio_pc_entra_sem_codigo(ip, host, esperado):
    assert rede.liberado(ip, host, {}) is esperado


def test_celular_entra_com_o_cookie_certo():
    assert rede.liberado("192.168.0.20", "192.168.0.10:8501", {rede.COOKIE_CODIGO: rede.codigo()})
    assert not rede.liberado("192.168.0.20", "192.168.0.10:8501", {rede.COOKIE_CODIGO: "ERRADO"})


def test_servidor_so_escuta_a_rede_quando_ligado(monkeypatch):
    monkeypatch.setattr(rede, "enderecos", lambda: ["192.168.0.10"])
    assert desktop.opcoes_de_rede() == ["--server.address=127.0.0.1"]
    rede.definir_ativa(True)
    assert desktop.opcoes_de_rede() == ["--server.address=0.0.0.0", "--server.corsAllowedOrigins=http://192.168.0.10"]
