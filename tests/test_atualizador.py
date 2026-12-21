"""Testes para o módulo de atualização automática (solar.atualizador)."""

from __future__ import annotations

import io
import subprocess
import sys
import zipfile
from pathlib import Path
from unittest.mock import patch

RAIZ_PROJETO = str(Path(__file__).resolve().parent.parent)
if RAIZ_PROJETO not in sys.path:
    sys.path.insert(0, RAIZ_PROJETO)

from solar import atualizador


def _criar_zip_memoria(arquivos: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for nome, conteudo in arquivos.items():
            zf.writestr(nome, conteudo)
    return buf.getvalue()


def test_ler_e_gravar_versao_local(tmp_path: Path) -> None:
    assert atualizador.ler_versao_local(tmp_path) == ""

    atualizador.gravar_versao_local(tmp_path, "v-auto-abc1234")
    assert atualizador.ler_versao_local(tmp_path) == "v-auto-abc1234"


def test_ler_versao_local_json_invalido(tmp_path: Path) -> None:
    (tmp_path / atualizador.ARQUIVO_VERSAO).write_text("{invalido", encoding="utf-8")
    assert atualizador.ler_versao_local(tmp_path) == ""


def test_aplicar_pacote_release_preserva_dados_locais(tmp_path: Path) -> None:
    (tmp_path / "data" / "pdfs").mkdir(parents=True)
    (tmp_path / "backups").mkdir()

    (tmp_path / "data" / "solar.db").write_bytes(b"banco-original")
    (tmp_path / "data" / "faturas_acumuladas.json").write_text('{"local": true}', encoding="utf-8")
    (tmp_path / "data" / "cache_faturas.json").write_text('{"cache": 1}', encoding="utf-8")
    (tmp_path / "data" / "pdfs" / "jan.pdf").write_bytes(b"pdf-local")
    (tmp_path / "backups" / "backup_01.db").write_bytes(b"backup-local")
    (tmp_path / ".env").write_text("CHAVE=secreta", encoding="utf-8")
    (tmp_path / "SolarROI.exe").write_bytes(b"exe-antigo")

    pacote = _criar_zip_memoria(
        {
            "SolarROI.exe": b"exe-novo",
            "_internal/app.py": b"print('v2')",
            "data/solar.db": b"banco-da-release-nao-deve-sobrescrever",
            "data/faturas_acumuladas.json": b"{}",
            "backups/backup_01.db": b"sobrescrito",
            ".env": b"CHAVE=vazia",
        }
    )

    atualizador.aplicar_pacote_release(pacote, tmp_path)

    assert (tmp_path / "SolarROI.exe").read_bytes() == b"exe-novo"
    assert (tmp_path / "_internal" / "app.py").read_bytes() == b"print('v2')"
    assert (tmp_path / "data" / "solar.db").read_bytes() == b"banco-original"
    assert (tmp_path / "data" / "faturas_acumuladas.json").read_text(encoding="utf-8") == '{"local": true}'
    assert (tmp_path / "data" / "cache_faturas.json").read_text(encoding="utf-8") == '{"cache": 1}'
    assert (tmp_path / "data" / "pdfs" / "jan.pdf").read_bytes() == b"pdf-local"
    assert (tmp_path / "backups" / "backup_01.db").read_bytes() == b"backup-local"
    assert (tmp_path / ".env").read_text(encoding="utf-8") == "CHAVE=secreta"


def test_aplicar_pacote_release_com_pasta_raiz_unica(tmp_path: Path) -> None:
    pacote = _criar_zip_memoria(
        {
            "SolarROI/SolarROI.exe": b"binario-v2",
            "SolarROI/solar/modulo.py": b"x = 2",
        }
    )

    atualizador.aplicar_pacote_release(pacote, tmp_path)

    assert (tmp_path / "SolarROI.exe").read_bytes() == b"binario-v2"
    assert (tmp_path / "solar" / "modulo.py").read_bytes() == b"x = 2"


def test_atualizar_automaticamente_release_nova(tmp_path: Path) -> None:
    atualizador.gravar_versao_local(tmp_path, "v1.0.0")
    pacote = _criar_zip_memoria({"SolarROI.exe": b"novo-binario"})
    release = {
        "tag_name": "v2.0.0",
        "assets": [{"name": "SolarROI-windows.zip", "browser_download_url": "https://example.test/app.zip"}],
    }

    with (
        patch.object(atualizador, "consultar_ultima_release", return_value=release),
        patch.object(atualizador, "_baixar_bytes", return_value=pacote),
    ):
        res = atualizador.atualizar_automaticamente(tmp_path)

    assert res.atualizado is True
    assert res.modo == "release"
    assert res.versao_anterior == "v1.0.0"
    assert res.versao_nova == "v2.0.0"
    assert (tmp_path / "SolarROI.exe").read_bytes() == b"novo-binario"
    assert atualizador.ler_versao_local(tmp_path) == "v2.0.0"


def test_atualizar_automaticamente_ja_atualizado(tmp_path: Path) -> None:
    atualizador.gravar_versao_local(tmp_path, "v2.0.0")
    release = {
        "tag_name": "v2.0.0",
        "assets": [{"name": "SolarROI-windows.zip", "browser_download_url": "https://example.test/app.zip"}],
    }

    with (
        patch.object(atualizador, "consultar_ultima_release", return_value=release),
        patch.object(atualizador, "_baixar_bytes") as mock_baixar,
    ):
        res = atualizador.atualizar_automaticamente(tmp_path)

    assert res.atualizado is False
    assert res.modo == "atual"
    assert res.versao_nova == "v2.0.0"
    mock_baixar.assert_not_called()


def test_atualizar_automaticamente_offline(tmp_path: Path) -> None:
    atualizador.gravar_versao_local(tmp_path, "v1.0.0")

    with patch.object(atualizador, "consultar_ultima_release", return_value=None):
        res = atualizador.atualizar_automaticamente(tmp_path)

    assert res.atualizado is False
    assert res.modo == "offline"
    assert res.versao_anterior == "v1.0.0"


def _cp(returncode: int = 0, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=["git"], returncode=returncode, stdout=stdout, stderr=stderr)


def test_atualizar_via_git_sucesso(tmp_path: Path) -> None:
    respostas = [
        _cp(0, "aaaa1111\n"),  # rev-parse HEAD
        _cp(0, "aaaa111\n"),   # rev-parse --short HEAD
        _cp(0, ""),            # fetch origin master
        _cp(0, "bbbb2222\n"),  # rev-parse origin/master
        _cp(0, "bbbb222\n"),   # rev-parse --short origin/master
        _cp(0, ""),            # status --porcelain --untracked-files=no
        _cp(0, "Updating aaaa111..bbbb222\n"),  # pull --ff-only
    ]

    with patch("solar.atualizador.subprocess.run", side_effect=respostas):
        res = atualizador.atualizar_via_git(tmp_path)

    assert res.atualizado is True
    assert res.modo == "git"
    assert res.versao_anterior == "aaaa111"
    assert res.versao_nova == "bbbb222"
    assert atualizador.ler_versao_local(tmp_path) == "bbbb222"


def test_atualizar_via_git_arvore_suja_avisa(tmp_path: Path) -> None:
    respostas = [
        _cp(0, "aaaa1111\n"),
        _cp(0, "aaaa111\n"),
        _cp(0, ""),
        _cp(0, "bbbb2222\n"),
        _cp(0, "bbbb222\n"),
        _cp(0, " M app.py\n"),
    ]

    with patch("solar.atualizador.subprocess.run", side_effect=respostas) as mock_run:
        res = atualizador.atualizar_via_git(tmp_path)

    assert res.atualizado is False
    assert res.modo == "erro"
    assert "alterações locais" in res.mensagem.lower()
    assert mock_run.call_count == 6


def test_atualizar_via_git_ja_atualizado(tmp_path: Path) -> None:
    respostas = [
        _cp(0, "aaaa1111\n"),
        _cp(0, "aaaa111\n"),
        _cp(0, ""),
        _cp(0, "aaaa1111\n"),
        _cp(0, "aaaa111\n"),
    ]

    with patch("solar.atualizador.subprocess.run", side_effect=respostas):
        res = atualizador.atualizar_via_git(tmp_path)

    assert res.atualizado is False
    assert res.modo == "atual"


def test_atualizar_via_git_offline(tmp_path: Path) -> None:
    respostas = [
        _cp(0, "aaaa1111\n"),
        _cp(0, "aaaa111\n"),
        _cp(128, "", "fatal: unable to access 'https://github.com/...': Could not resolve host"),
    ]

    with patch("solar.atualizador.subprocess.run", side_effect=respostas):
        res = atualizador.atualizar_via_git(tmp_path)

    assert res.atualizado is False
    assert res.modo == "offline"


def test_atualizar_automaticamente_usa_git_quando_tem_pasta_git(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    esperado = atualizador.ResultadoAtualizacao(True, "git", "111", "222", "ok")

    with patch.object(atualizador, "atualizar_via_git", return_value=esperado) as mock_git:
        res = atualizador.atualizar_automaticamente(tmp_path)

    assert res == esperado
    mock_git.assert_called_once()
