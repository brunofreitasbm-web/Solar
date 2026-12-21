import argparse
import json
from pathlib import Path
import sys

from solar.faturas.armazenamento_mensal import (
    CAMINHO_CACHE_PADRAO,
    CAMINHO_JSON_PADRAO,
    carregar_acumulado,
    exportar_csv,
    exportar_markdown,
)
from solar.faturas.processador_lote import ResumoLote, coletar_arquivos, processar_lote

FORMATOS_VALIDOS = ("markdown", "csv", "json", "todos")


def _criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m solar.faturas.cli",
        description="Processamento automático de faturas da Equatorial (PDF e texto).",
    )
    parser.add_argument("--pasta", type=Path, help="Pasta com faturas (.pdf/.txt) para varrer recursivamente.")
    parser.add_argument("--arquivos", nargs="+", type=Path, help="Arquivos individuais de fatura (.pdf/.txt).")
    parser.add_argument(
        "--formato",
        choices=FORMATOS_VALIDOS,
        default="markdown",
        help="Formato de saída do relatório (padrão: markdown).",
    )
    parser.add_argument("--saida", type=Path, help="Arquivo ou pasta opcional para salvar o relatório.")
    parser.add_argument(
        "--json-db",
        type=Path,
        default=CAMINHO_JSON_PADRAO,
        help="Caminho alternativo para o JSON acumulado de faturas.",
    )
    parser.add_argument("--forcar", action="store_true", help="Ignora o cache SHA-256 e reprocessa os arquivos.")
    parser.add_argument("--sem-sqlite", action="store_true", help="Não grava no banco SQLite.")
    parser.add_argument("-v", "--verbose", action="store_true", help="Exibe detalhes de cada arquivo processado.")
    return parser


def _caminho_cache_para(caminho_json: Path) -> Path:
    if caminho_json.resolve() == CAMINHO_JSON_PADRAO.resolve():
        return CAMINHO_CACHE_PADRAO
    return caminho_json.parent / "cache_faturas.json"


def _renderizar_formatos(dados: dict[str, list[dict]], formato: str) -> dict[str, str]:
    saidas: dict[str, str] = {}
    if formato in ("markdown", "todos"):
        saidas["markdown"] = exportar_markdown(dados)
    if formato in ("csv", "todos"):
        saidas["csv"] = exportar_csv(dados)
    if formato in ("json", "todos"):
        saidas["json"] = json.dumps(dados, ensure_ascii=False, indent=2)
    return saidas


def _salvar_relatorio(destino: Path, saidas: dict[str, str]) -> None:
    extensoes = {"markdown": ".md", "csv": ".csv", "json": ".json"}
    if len(saidas) == 1 and not (destino.exists() and destino.is_dir()):
        destino.parent.mkdir(parents=True, exist_ok=True)
        conteudo = next(iter(saidas.values()))
        destino.write_text(conteudo, encoding="utf-8")
        return

    destino.mkdir(parents=True, exist_ok=True)
    for nome_fmt, conteudo in saidas.items():
        (destino / f"faturas{extensoes[nome_fmt]}").write_text(conteudo, encoding="utf-8")


def _imprimir_resumo(resumo: ResumoLote, verbose: bool) -> None:
    print(
        f"Processados: {resumo.total} | Salvas: {resumo.salvas} | "
        f"Cache: {resumo.em_cache} | Erros: {resumo.erros}"
    )
    if not verbose:
        return
    for item in resumo.itens:
        detalhe = f" ({item.erro})" if item.erro else ""
        print(f"  - [{item.status}] {item.arquivo}{detalhe}")
        for alerta in item.alertas:
            print(f"      [{alerta.severidade}] {alerta.campo}: {alerta.mensagem}")


def main(argv: list[str] | None = None) -> int:
    args = _criar_parser().parse_args(argv)
    entradas: list[Path] = []
    if args.pasta:
        entradas.append(args.pasta)
    if args.arquivos:
        entradas.extend(args.arquivos)

    arquivos = coletar_arquivos(entradas)
    if not arquivos:
        print("Nenhum arquivo de fatura (.pdf ou .txt) encontrado.", file=sys.stderr)
        return 1

    caminho_cache = _caminho_cache_para(args.json_db)
    resumo = processar_lote(
        arquivos,
        usar_cache=not args.forcar,
        salvar_sqlite=not args.sem_sqlite,
        caminho_json=args.json_db,
        caminho_cache=caminho_cache,
    )
    _imprimir_resumo(resumo, args.verbose)

    dados = carregar_acumulado(args.json_db)
    saidas = _renderizar_formatos(dados, args.formato)
    if args.saida:
        _salvar_relatorio(args.saida, saidas)

    for nome_fmt, conteudo in saidas.items():
        if len(saidas) > 1:
            print(f"\n--- {nome_fmt.upper()} ---")
        print(conteudo)

    return 1 if resumo.erros == resumo.total and resumo.total > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
