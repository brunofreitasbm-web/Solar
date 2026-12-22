"""Backup do banco de dados (e, opcionalmente, dos PDFs das faturas) em arquivos .zip.

Aponte a pasta de destino para uma pasta sincronizada (Google Drive, OneDrive, Dropbox) e a
cópia sai do computador sozinha."""

import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import BinaryIO

from solar import config

PADRAO_NOME = "solar_*.zip"


class BackupInvalido(ValueError):
    """O arquivo escolhido não é um backup do Solar; o banco atual não foi tocado."""


def _destino(pasta: Path | str | None) -> Path:
    destino = Path(pasta) if pasta else config.PASTA_BACKUP
    destino.mkdir(parents=True, exist_ok=True)
    return destino


def listar_backups(pasta: Path | str | None = None) -> list[Path]:
    return sorted(_destino(pasta).glob(PADRAO_NOME), reverse=True)


def fazer_backup(pasta: Path | str | None = None, incluir_pdfs: bool = False, agora: datetime | None = None) -> Path:
    """Copia o banco com a API de backup do SQLite (consistente mesmo com o app aberto),
    compacta e apaga os mais antigos além do limite de backups mantidos."""
    destino = _destino(pasta)
    agora = agora or datetime.now()
    arquivo = destino / f"solar_{agora:%Y%m%d_%H%M%S}.zip"

    with tempfile.TemporaryDirectory() as tmp:
        copia = Path(tmp) / "solar.db"
        origem, saida = sqlite3.connect(config.CAMINHO_DB), sqlite3.connect(copia)
        try:
            origem.backup(saida)
        finally:
            origem.close()
            saida.close()
        with zipfile.ZipFile(arquivo, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(copia, "solar.db")
            if incluir_pdfs and config.PASTA_PDFS.exists():
                for pdf in config.PASTA_PDFS.glob("*.pdf"):
                    zf.write(pdf, f"pdfs/{pdf.name}")

    for antigo in listar_backups(destino)[config.BACKUPS_MANTIDOS:]:
        antigo.unlink()
    return arquivo


def backup_automatico_se_necessario(
    pasta: Path | str | None = None, dias: int = config.DIAS_ENTRE_BACKUPS_AUTOMATICOS, agora: datetime | None = None
) -> Path | None:
    """Faz backup se o último tem mais de `dias` dias (ou se não há nenhum)."""
    if not config.CAMINHO_DB.exists():
        return None
    agora = agora or datetime.now()
    existentes = listar_backups(pasta)
    if existentes:
        ultimo = datetime.fromtimestamp(existentes[0].stat().st_mtime)
        if agora - ultimo < timedelta(days=dias):
            return None
    return fazer_backup(pasta, agora=agora)


def _extrair_banco(arquivo: Path | BinaryIO, pasta: str) -> Path:
    try:
        with zipfile.ZipFile(arquivo) as zf:
            banco = Path(zf.extract("solar.db", pasta))
        con = sqlite3.connect(banco)
        try:
            con.execute("SELECT 1 FROM sqlite_master").fetchone()
        finally:
            con.close()
    except (zipfile.BadZipFile, KeyError, sqlite3.DatabaseError) as erro:
        raise BackupInvalido("Este arquivo não é um backup do Solar. Escolha o .zip que começa com “solar_”.") from erro
    return banco


def restaurar_backup(arquivo: Path | BinaryIO) -> Path:
    """Troca o banco atual pelo do backup, guardando antes uma cópia do atual ao lado."""
    segurança = config.CAMINHO_DB.with_name(f"solar_antes_de_restaurar_{datetime.now():%Y%m%d_%H%M%S}.db")
    with tempfile.TemporaryDirectory() as tmp:
        banco = _extrair_banco(arquivo, tmp)
        if config.CAMINHO_DB.exists():
            shutil.copy2(config.CAMINHO_DB, segurança)
        shutil.copy2(banco, config.CAMINHO_DB)
    return segurança
