"""Ponto de entrada do SolarAtualizador.exe: atualiza e abre o Solar ROI."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from solar.atualizador import REPO_PADRAO, atualizar_automaticamente


def _pasta_base() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _encontrar_executavel_app(base: Path) -> Path | None:
    candidatos = (
        base / "SolarROI.exe",
        base / "SolarROI" / "SolarROI.exe",
        base / "dist" / "SolarROI" / "SolarROI.exe",
    )
    for caminho in candidatos:
        if caminho.is_file():
            return caminho
    return None


def _destino_atualizacao(base: Path) -> Path:
    if (base / ".git").exists() and not getattr(sys, "frozen", False):
        return base
    exe = _encontrar_executavel_app(base)
    return exe.parent if exe else base


def _iniciar_aplicativo(base: Path) -> bool:
    exe = _encontrar_executavel_app(base)
    if exe:
        subprocess.Popen([str(exe)], cwd=str(exe.parent))
        return True

    script = base / "run_app.py"
    if not script.is_file():
        print("Não encontrei SolarROI.exe nem run_app.py para iniciar o aplicativo.")
        return False

    python_venv = base / ".venv" / "Scripts" / "pythonw.exe"
    interpretador = python_venv if python_venv.is_file() else Path(sys.executable)
    subprocess.Popen([str(interpretador), str(script)], cwd=str(base))
    return True


def _criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Atualiza e inicia o Solar ROI.")
    parser.add_argument("--apenas-atualizar", action="store_true", help="Atualiza sem abrir o aplicativo.")
    parser.add_argument("--forcar", action="store_true", help="Força a reaplicação da última release.")
    parser.add_argument("--repo", default=REPO_PADRAO, help="Repositório GitHub (dono/nome).")
    parser.add_argument("--dir", dest="diretorio", default=None, help="Pasta da instalação.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _criar_parser().parse_args(argv)
    base = Path(args.diretorio).resolve() if args.diretorio else _pasta_base()
    destino = _destino_atualizacao(base)

    print("Verificando atualizações do Solar ROI...")
    resultado = atualizar_automaticamente(destino, repo=args.repo, forcar=args.forcar)
    print(f"[{resultado.modo}] {resultado.mensagem}")

    if args.apenas_atualizar:
        return 1 if resultado.modo == "erro" else 0

    return 0 if _iniciar_aplicativo(base) else 1


if __name__ == "__main__":
    sys.exit(main())
