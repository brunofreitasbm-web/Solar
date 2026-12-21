"""Automação de atualização do Solar ROI via Git ou GitHub Releases."""

from __future__ import annotations

import argparse
import io
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

REPO_PADRAO = "brunofreitasbm-web/Solar"
BRANCH_PADRAO = "master"
ARQUIVO_VERSAO = "versao_instalada.json"
TIMEOUT_HTTP = 10

_USER_AGENT = "SolarROI-Atualizador/1.0"
_PASTAS_PRESERVADAS = frozenset({"data", "backups"})
_ARQUIVOS_PRESERVADOS = frozenset({".env", ARQUIVO_VERSAO})


@dataclass
class ResultadoAtualizacao:
    atualizado: bool
    modo: str  # "release" | "git" | "atual" | "offline" | "erro"
    versao_anterior: str
    versao_nova: str
    mensagem: str


def ler_versao_local(raiz: Path) -> str:
    caminho = Path(raiz) / ARQUIVO_VERSAO
    if not caminho.is_file():
        return ""
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ""
    versao = dados.get("versao", "")
    return str(versao).strip() if versao else ""


def gravar_versao_local(raiz: Path, versao: str) -> None:
    destino = Path(raiz) / ARQUIVO_VERSAO
    destino.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "versao": versao,
        "atualizado_em": datetime.now(timezone.utc).isoformat(),
    }
    destino.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def _requisitar_json(url: str, timeout: float = TIMEOUT_HTTP) -> dict | None:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": _USER_AGENT,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return None


def consultar_ultima_release(repo: str = REPO_PADRAO, timeout: float = TIMEOUT_HTTP) -> dict | None:
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    dados = _requisitar_json(url, timeout=timeout)
    return dados if isinstance(dados, dict) else None


def consultar_ultimo_commit(
    repo: str = REPO_PADRAO,
    branch: str = BRANCH_PADRAO,
    timeout: float = TIMEOUT_HTTP,
) -> str | None:
    url = f"https://api.github.com/repos/{repo}/commits/{branch}"
    dados = _requisitar_json(url, timeout=timeout)
    if not isinstance(dados, dict):
        return None
    sha = dados.get("sha")
    return str(sha) if sha else None


def _executar_git(raiz: Path, args: list[str], timeout: float = TIMEOUT_HTTP * 3) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(raiz), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _obter_sha(raiz: Path, ref: str) -> tuple[str, str]:
    completo = _executar_git(raiz, ["rev-parse", ref])
    curto = _executar_git(raiz, ["rev-parse", "--short", ref])
    return completo.stdout.strip(), curto.stdout.strip()


def _arvore_suja_rastreada(raiz: Path) -> bool:
    status = _executar_git(raiz, ["status", "--porcelain", "--untracked-files=no"])
    return bool(status.stdout.strip())


def _erro_parece_offline(stderr: str) -> bool:
    texto = stderr.lower()
    sinais = ("could not resolve", "unable to access", "failed to connect", "timed out", "network")
    return any(sinal in texto for sinal in sinais)


def atualizar_via_git(raiz: Path, branch: str = BRANCH_PADRAO) -> ResultadoAtualizacao:
    raiz = Path(raiz)
    try:
        head_full, head_curto = _obter_sha(raiz, "HEAD")
        fetch = _executar_git(raiz, ["fetch", "origin", branch])
    except FileNotFoundError:
        return ResultadoAtualizacao(False, "erro", "", "", "Git não encontrado no sistema.")
    except subprocess.TimeoutExpired:
        return ResultadoAtualizacao(False, "offline", "", "", "Tempo esgotado ao consultar o GitHub.")

    if fetch.returncode != 0:
        modo = "offline" if _erro_parece_offline(fetch.stderr) else "erro"
        msg = "Sem conexão com o GitHub." if modo == "offline" else f"Falha ao buscar atualizações: {fetch.stderr.strip()}"
        return ResultadoAtualizacao(False, modo, head_curto, head_curto, msg)

    remoto_full, remoto_curto = _obter_sha(raiz, f"origin/{branch}")
    if not remoto_full or head_full == remoto_full:
        return ResultadoAtualizacao(False, "atual", head_curto, head_curto, "Aplicativo já está na versão mais recente.")

    if _arvore_suja_rastreada(raiz):
        return ResultadoAtualizacao(
            False,
            "erro",
            head_curto,
            remoto_curto,
            "Existem alterações locais não salvas em arquivos rastreados. Salve ou descarte antes de atualizar.",
        )

    pull = _executar_git(raiz, ["pull", "--ff-only", "origin", branch])
    if pull.returncode != 0:
        return ResultadoAtualizacao(
            False,
            "erro",
            head_curto,
            remoto_curto,
            f"Não foi possível aplicar fast-forward: {pull.stderr.strip()}",
        )

    gravar_versao_local(raiz, remoto_curto)
    return ResultadoAtualizacao(
        True,
        "git",
        head_curto,
        remoto_curto,
        f"Atualizado via Git ({head_curto} -> {remoto_curto}).",
    )


def _deve_preservar(relativo: Path) -> bool:
    if not relativo.parts:
        return True
    if relativo.parts[0] in _PASTAS_PRESERVADAS:
        return True
    return len(relativo.parts) == 1 and relativo.name in _ARQUIVOS_PRESERVADOS


def _resolver_raiz_extracao(pasta_temp: Path) -> Path:
    itens = list(pasta_temp.iterdir())
    if len(itens) == 1 and itens[0].is_dir() and itens[0].name not in _PASTAS_PRESERVADAS and itens[0].name != "_internal":
        return itens[0]
    return pasta_temp


def _extrair_zip_seguro(arquivo_zip: zipfile.ZipFile, pasta_temp: Path) -> None:
    base = pasta_temp.resolve()
    for membro in arquivo_zip.infolist():
        alvo = (base / membro.filename).resolve()
        if base != alvo and base not in alvo.parents:
            raise ValueError(f"Caminho inválido no pacote ZIP: {membro.filename}")
    arquivo_zip.extractall(base)


def aplicar_pacote_release(zip_bytes: bytes, destino: Path) -> None:
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="solar_update_") as tmp:
        pasta_temp = Path(tmp)
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as arquivo_zip:
            _extrair_zip_seguro(arquivo_zip, pasta_temp)

        origem = _resolver_raiz_extracao(pasta_temp)
        for item in origem.rglob("*"):
            if item.is_dir():
                continue
            relativo = item.relative_to(origem)
            if _deve_preservar(relativo):
                continue
            alvo = destino / relativo
            alvo.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, alvo)


def _selecionar_url_zip(release: dict) -> str | None:
    assets = release.get("assets") or []
    zips = [a for a in assets if str(a.get("name", "")).lower().endswith(".zip") and a.get("browser_download_url")]
    if not zips:
        return None
    for asset in zips:
        nome = str(asset["name"]).lower()
        if "windows" in nome or "solar" in nome:
            return str(asset["browser_download_url"])
    return str(zips[0]["browser_download_url"])


def _baixar_bytes(url: str, timeout: float = TIMEOUT_HTTP * 6) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _atualizar_via_release(
    raiz: Path,
    repo: str,
    forcar: bool,
    timeout: float = TIMEOUT_HTTP,
) -> ResultadoAtualizacao:
    versao_local = ler_versao_local(raiz)
    release = consultar_ultima_release(repo=repo, timeout=timeout)
    if not release:
        return ResultadoAtualizacao(
            False,
            "offline",
            versao_local,
            versao_local,
            "Sem conexão ou nenhuma release publicada no GitHub.",
        )

    tag = str(release.get("tag_name") or release.get("name") or "").strip()
    if not forcar and tag and tag == versao_local:
        return ResultadoAtualizacao(False, "atual", versao_local, tag, f"Já está na versão mais recente ({tag}).")

    url_zip = _selecionar_url_zip(release)
    if not url_zip:
        return ResultadoAtualizacao(
            False,
            "erro",
            versao_local,
            tag,
            "Release encontrada sem pacote .zip disponível para download.",
        )

    try:
        zip_bytes = _baixar_bytes(url_zip, timeout=timeout * 6)
    except (urllib.error.URLError, TimeoutError, OSError):
        return ResultadoAtualizacao(False, "offline", versao_local, tag, "Falha de conexão ao baixar a atualização.")

    try:
        aplicar_pacote_release(zip_bytes, raiz)
    except (zipfile.BadZipFile, OSError, ValueError) as exc:
        return ResultadoAtualizacao(False, "erro", versao_local, tag, f"Erro ao aplicar pacote: {exc}")

    gravar_versao_local(raiz, tag)
    return ResultadoAtualizacao(True, "release", versao_local, tag, f"Atualizado para {tag} via GitHub Release.")


def atualizar_automaticamente(
    raiz: Path,
    *,
    repo: str = REPO_PADRAO,
    branch: str = BRANCH_PADRAO,
    forcar: bool = False,
) -> ResultadoAtualizacao:
    raiz = Path(raiz).resolve()
    congelado = getattr(sys, "frozen", False)
    if (raiz / ".git").exists() and not congelado:
        return atualizar_via_git(raiz, branch=branch)
    return _atualizar_via_release(raiz, repo=repo, forcar=forcar)


def _verificar_disponibilidade(raiz: Path, repo: str, branch: str) -> int:
    versao_local = ler_versao_local(raiz) or "(desconhecida)"
    release = consultar_ultima_release(repo=repo)
    commit = consultar_ultimo_commit(repo=repo, branch=branch)
    if not release and not commit:
        print(f"Versão local: {versao_local} | Status: offline")
        return 0
    tag = release.get("tag_name") if release else "(sem release)"
    sha_curto = commit[:7] if commit else "(indisponível)"
    print(f"Versão local: {versao_local} | Última release: {tag} | Último commit ({branch}): {sha_curto}")
    return 0


def _criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Atualizador automático do Solar ROI.")
    parser.add_argument("--verificar", action="store_true", help="Apenas consulta a versão remota sem atualizar.")
    parser.add_argument("--forcar", action="store_true", help="Força a reaplicação da última release.")
    parser.add_argument("--repo", default=REPO_PADRAO, help="Repositório GitHub no formato dono/nome.")
    parser.add_argument("--branch", default=BRANCH_PADRAO, help="Branch Git para atualização.")
    parser.add_argument("--dir", dest="diretorio", default=".", help="Pasta raiz da instalação.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _criar_parser().parse_args(argv)
    raiz = Path(args.diretorio).resolve()
    if args.verificar:
        return _verificar_disponibilidade(raiz, repo=args.repo, branch=args.branch)

    resultado = atualizar_automaticamente(raiz, repo=args.repo, branch=args.branch, forcar=args.forcar)
    print(f"[{resultado.modo}] {resultado.mensagem}")
    return 1 if resultado.modo == "erro" else 0


if __name__ == "__main__":
    sys.exit(main())
