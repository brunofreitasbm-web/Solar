"""Monta a pasta que vai dentro do APK: Streamlit para navegador (stlite), Python (Pyodide), pacotes e o Solar.

Uso: python montar.py PASTA_DE_SAIDA
"""

import hashlib
import importlib.util
import json
import py_compile
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

VERSAO_STLITE = "1.14.0"
SHA256_STLITE = "ca5ab1808047b97a7788e815f822f75357b7b934d3d0a59b881b15af43975acb"
VERSAO_PYODIDE = "314.0.8"
SHA256_LOCK = "5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010"
URL_STLITE = f"https://registry.npmjs.org/@stlite/browser/-/browser-{VERSAO_STLITE}.tgz"
URL_PYODIDE = f"https://cdn.jsdelivr.net/pyodide/v{VERSAO_PYODIDE}/full"

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
CACHE = AQUI / ".cache"
SHA256_NUCLEO = {
    "pyodide.js": "d4e1e0f06c29162eadf0c3f323c746884242b257d1faa94760442a4ac929e9a1",
    "pyodide.mjs": "1bb8cc14f9405aaa7cd4e00c12edd0a8539de9cc026618d6ee5a9663f367dc70",
    "pyodide.asm.mjs": "22514b8be6980e28a02c8b1d6387ce8dfe666fc4edf8d547cff5dce29ff4d972",
    "pyodide.asm.wasm": "e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329",
    "python_stdlib.zip": "2bd3394a145bfbbe5bbc9d9d6ab9136abbb986c6fef6c142b3a2962227aa5c28",
}
PASTAS_DO_SOLAR = ("solar", "paginas", "assets", ".streamlit")
# Pedidos pelo próprio Solar; o resto vem pelas dependências de cada um.
PACOTES_DO_SOLAR = ("numpy-financial", "openpyxl", "pandas", "pdfplumber", "plotly", "python-dotenv", "reportlab", "requests")
# O pypdfium2 é binário e não existe para o navegador: só serviria para ler o QR do Pix (ver pypdfium2.py).
DISPENSADOS = {"pypdfium2"}
# O plotly.js já vem no stlite; a cópia do pacote Python só pesaria no APK e na abertura.
DESCARTADOS = ("plotly/package_data/plotly.min.js",)
VERSAO_PYTHON = (3, 14)  # a do Pyodide: o código compilado só serve para a mesma versão


def _normalizar(nome: str) -> str:
    return re.sub(r"[-_.]+", "-", nome).lower()


def _sha256(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def baixar(url: str, sha256: str) -> Path:
    destino = CACHE / sha256 / url.rsplit("/", 1)[1]
    if destino.exists():
        return destino
    with urllib.request.urlopen(url, timeout=120) as resposta:
        dados = resposta.read()
    if _sha256(dados) != sha256:
        raise SystemExit(f"{url} não confere com o sha256 esperado ({_sha256(dados)}).")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(dados)
    return destino


def compilar(pasta: Path) -> None:
    """Sem isto o celular recompilaria milhares de arquivos a cada abertura. O hash 'unchecked' dispensa datas iguais."""
    for fonte in pasta.rglob("*.py"):
        destino = importlib.util.cache_from_source(str(fonte))
        try:
            py_compile.compile(str(fonte), destino, dfile=fonte.relative_to(pasta).as_posix(), doraise=True,
                               invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
        except py_compile.PyCompileError:  # modelos de código dentro de alguns pacotes não são Python válido
            continue


def _zipar(pasta: Path, destino: Path) -> None:
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as zf:
        for arquivo in sorted(p for p in pasta.rglob("*") if p.is_file()):
            zf.write(arquivo, arquivo.relative_to(pasta).as_posix())


def compilar_wheel(wheel: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(wheel) as zf:
            zf.extractall(tmp)
        for descartado in DESCARTADOS:
            (Path(tmp) / descartado).unlink(missing_ok=True)
        compilar(Path(tmp))
        _zipar(Path(tmp), wheel)


def _dependencias(wheel: Path) -> list[str]:
    with zipfile.ZipFile(wheel) as zf:
        metadados = zf.read(next(n for n in zf.namelist() if n.endswith(".dist-info/METADATA"))).decode()
    linhas = re.findall(r"^Requires-Dist: ([A-Za-z0-9._-]+)([^\n]*)", metadados, re.MULTILINE)
    return [n for nome, resto in linhas if "extra ==" not in resto and (n := _normalizar(nome)) not in DISPENSADOS]


def _modulos(wheel: Path) -> list[str]:
    with zipfile.ZipFile(wheel) as zf:
        topo = {n.split("/")[0] for n in zf.namelist() if n.endswith(".py")}
    return sorted(t.removesuffix(".py") for t in topo if "." not in t.removesuffix(".py"))


def incluir_wheel(pacotes: dict, wheel: Path) -> None:
    """Descreve um wheel puro no pyodide-lock.json, para o Python do celular instalá-lo sem internet."""
    nome, versao = wheel.name.split("-")[:2]
    pacotes[_normalizar(nome)] = {
        "name": _normalizar(nome), "version": versao, "file_name": wheel.name, "install_dir": "site",
        "sha256": _sha256(wheel.read_bytes()), "package_type": "package", "imports": _modulos(wheel),
        "depends": _dependencias(wheel), "unvendored_tests": False,
    }


def necessarios(pacotes: dict, iniciais: list[str]) -> set[str]:
    vistos, fila = set(), [_normalizar(n) for n in iniciais]
    while fila:
        nome = fila.pop()
        if nome in vistos:
            continue
        if nome not in pacotes:
            raise SystemExit(f"Falta o pacote '{nome}': inclua em dependencias.txt.")
        vistos.add(nome)
        fila += [_normalizar(d) for d in pacotes[nome]["depends"]]
    return vistos


def montar_stlite(saida: Path) -> list[Path]:
    with tarfile.open(baixar(URL_STLITE, SHA256_STLITE)) as tar, tempfile.TemporaryDirectory() as tmp:
        tar.extractall(tmp, filter="data")
        shutil.copytree(Path(tmp) / "package" / "build", saida / "stlite", ignore=shutil.ignore_patterns("*.map", "*.d.ts"))
    return sorted((saida / "stlite" / "wheels").glob("*.whl"))


def montar_pyodide(saida: Path, wheels_stlite: list[Path]) -> list[str]:
    destino = saida / "pyodide"
    destino.mkdir()
    lock = json.loads(baixar(f"{URL_PYODIDE}/pyodide-lock.json", SHA256_LOCK).read_text(encoding="utf-8"))
    pacotes = lock["packages"]
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, "-m", "pip", "download", "--quiet", "--no-deps", "--only-binary=:all:", "--platform=any",
                        "--python-version=3.14", "--implementation=py", "--abi=none", "-d", tmp, "-r", AQUI / "dependencias.txt"], check=True)
        for wheel in sorted(Path(tmp).glob("*.whl")):
            incluir_wheel(pacotes, wheel)
            shutil.copy2(wheel, destino)

    dos_wheels = [d for w in wheels_stlite for d in _dependencias(w)]
    usados = necessarios(pacotes, ["micropip", *PACOTES_DO_SOLAR, *dos_wheels])
    lock["packages"] = {n: p for n, p in pacotes.items() if n in usados}
    a_baixar = [p for p in lock["packages"].values() if not (destino / p["file_name"]).exists()]
    with ThreadPoolExecutor(4) as pool:
        for arquivo in pool.map(lambda p: baixar(f"{URL_PYODIDE}/{p['file_name']}", p["sha256"]), a_baixar):
            shutil.copy2(arquivo, destino)
    for pacote in lock["packages"].values():
        wheel = destino / pacote["file_name"]
        if wheel.suffix == ".whl":
            compilar_wheel(wheel)
            pacote["sha256"] = _sha256(wheel.read_bytes())
    for nome, sha256 in SHA256_NUCLEO.items():
        shutil.copy2(baixar(f"{URL_PYODIDE}/{nome}", sha256), destino)
    (destino / "pyodide-lock.json").write_text(json.dumps(lock), encoding="utf-8")
    return sorted(usados - {"micropip"})


def montar_solar(saida: Path) -> None:
    ignorar = shutil.ignore_patterns("__pycache__")
    with tempfile.TemporaryDirectory() as tmp:
        for pasta in PASTAS_DO_SOLAR:
            shutil.copytree(RAIZ / pasta, Path(tmp) / pasta, ignore=ignorar)
        for arquivo in (RAIZ / "app.py", AQUI / "pypdfium2.py"):
            shutil.copy2(arquivo, tmp)
        compilar(Path(tmp))
        _zipar(Path(tmp), saida / "solar.zip")


def main() -> None:
    if sys.version_info[:2] != VERSAO_PYTHON:
        raise SystemExit("Rode com o Python {}.{}.".format(*VERSAO_PYTHON))
    saida = Path(sys.argv[1])
    shutil.rmtree(saida, ignore_errors=True)
    saida.mkdir(parents=True)
    wheels_stlite = montar_stlite(saida)
    pacotes = montar_pyodide(saida, wheels_stlite)
    for wheel in wheels_stlite:
        compilar_wheel(wheel)
    montar_solar(saida)
    pagina = (AQUI / "index.html").read_text(encoding="utf-8")
    (saida / "index.html").write_text(pagina.replace("/*PACOTES*/[]", json.dumps(pacotes)), encoding="utf-8")


if __name__ == "__main__":
    main()
