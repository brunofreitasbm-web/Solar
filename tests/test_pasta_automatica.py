from datetime import date, timedelta

import pytest

from solar import config, db
from solar.faturas import pasta_automatica as pasta, pendentes, repositorio
from solar.faturas.extracao import ResultadoExtracao
from solar.faturas.modelo import Fatura

FUTURO = (date.today() + timedelta(days=10)).isoformat()


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "CAMINHO_DB", tmp_path / "solar.db")
    monkeypatch.setattr(pasta, "CAMINHO_CACHE", tmp_path / "cache.json")
    monkeypatch.setattr(pasta, "CAMINHO_JSON", tmp_path / "acumulado.json")
    monkeypatch.setattr(pasta, "_vistos", {})
    avisadas = []
    monkeypatch.setattr(pasta.telegram, "notificar_fatura", avisadas.append)

    def extrair(nome, conteudo):
        uc, mes, vencimento = conteudo.decode().split(";")
        faltando = [] if uc else ["uc"]
        return ResultadoExtracao(Fatura(uc=uc, mes_ref=mes, total_rs=10, vencimento=vencimento,
                                        arquivo=nome, campos_faltando=faltando))

    monkeypatch.setattr(pasta.extracao, "extrair", extrair)
    origem = tmp_path / "faturas"
    (origem / "sub").mkdir(parents=True)
    return origem, avisadas


def test_le_subpastas_uma_vez_e_separa_incompletas(ambiente):
    origem, _ = ambiente
    (origem / "a.pdf").write_text("111;2026-01;2026-02-01")
    (origem / "sub" / "b.PDF").write_text(";2026-01;2026-02-01")

    primeira = pasta.sincronizar(origem)
    segunda = pasta.sincronizar(origem)

    assert (primeira.salvas, primeira.para_revisar) == (1, 1)
    assert (segunda.salvas, segunda.para_revisar) == (0, 0)
    assert len(repositorio.tabela()) == 1
    assert pendentes.contar() == 1


def test_so_avisa_no_telegram_fatura_a_vencer(ambiente):
    origem, avisadas = ambiente
    (origem / "antiga.pdf").write_text("111;2025-01;2025-02-01")
    (origem / "nova.pdf").write_text(f"222;2026-12;{FUTURO}")

    pasta.sincronizar(origem)

    assert [f.uc for f in avisadas] == ["222"]


def test_falha_em_um_arquivo_nao_para_os_outros_e_tenta_de_novo(ambiente, monkeypatch):
    origem, _ = ambiente
    (origem / "a.pdf").write_text("quebrado")
    (origem / "b.pdf").write_text("111;2026-01;2026-02-01")

    primeira = pasta.sincronizar(origem)
    (origem / "a.pdf").write_text("222;2026-01;2026-02-01")
    segunda = pasta.sincronizar(origem)

    assert (primeira.salvas, len(primeira.erros)) == (1, 1)
    assert segunda.salvas == 1


def test_pasta_configurada_tem_prioridade(ambiente, monkeypatch):
    origem, _ = ambiente
    monkeypatch.setattr(config, "PASTAS_DRIVE_CONHECIDAS", ())
    assert pasta.pasta_faturas() == config.PASTA_GOOGLE_DRIVE
    pasta.definir_pasta(str(origem))
    assert pasta.pasta_faturas() == origem
