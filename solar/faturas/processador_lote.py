from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from solar.faturas import extracao, parser_equatorial, repositorio
from solar.faturas.armazenamento_mensal import (
    CAMINHO_CACHE_PADRAO,
    CAMINHO_JSON_PADRAO,
    carregar_cache,
    hash_conteudo,
    registrar_cache,
    salvar_fatura_acumulada,
)
from solar.faturas.modelo import Fatura
from solar.faturas.validacao import AlertaValidacao, validar_fatura

EXTENSOES_TEXTO = {".txt", ".text"}
EXTENSOES_SUPORTADAS = {".pdf", ".txt", ".text"}


@dataclass
class ItemProcessado:
    arquivo: str
    status: str
    fatura: Fatura | None = None
    alertas: list[AlertaValidacao] = field(default_factory=list)
    erro: str = ""


@dataclass
class ResumoLote:
    total: int
    salvas: int
    em_cache: int
    erros: int
    itens: list[ItemProcessado]


def _decodificar_texto(conteudo: bytes) -> str:
    try:
        return conteudo.decode("utf-8")
    except UnicodeDecodeError:
        return conteudo.decode("latin-1")


def extrair_automatico(nome: str, conteudo: bytes) -> Fatura:
    extensao = Path(nome).suffix.lower()
    if extensao in EXTENSOES_TEXTO:
        fatura = parser_equatorial.interpretar(_decodificar_texto(conteudo))
    elif extensao == ".pdf":
        fatura = extracao.extrair(nome, conteudo).fatura
    else:
        raise ValueError(f"Formato de arquivo não suportado: '{nome}'.")

    if not fatura.arquivo:
        fatura.arquivo = Path(nome).name
    fatura.origem = "lote"
    return fatura


def processar_arquivo_bytes(
    nome: str,
    conteudo: bytes,
    *,
    usar_cache: bool = True,
    salvar_sqlite: bool = True,
    caminho_json: Path = CAMINHO_JSON_PADRAO,
    caminho_cache: Path = CAMINHO_CACHE_PADRAO,
) -> ItemProcessado:
    digest = hash_conteudo(conteudo)
    if usar_cache and digest in carregar_cache(caminho_cache):
        return ItemProcessado(arquivo=nome, status="cache")

    try:
        fatura = extrair_automatico(nome, conteudo)
        alertas = validar_fatura(fatura)
        salvar_fatura_acumulada(fatura, alertas, caminho=caminho_json)
        if salvar_sqlite and fatura.uc and fatura.mes_ref:
            repositorio.salvar(fatura)
        registrar_cache(
            digest,
            {
                "arquivo": nome,
                "uc": fatura.uc,
                "mes_ref": fatura.mes_ref,
                "processado_em": datetime.now(timezone.utc).isoformat(),
            },
            caminho=caminho_cache,
        )
        return ItemProcessado(arquivo=nome, status="salva", fatura=fatura, alertas=alertas)
    except Exception as exc:
        return ItemProcessado(arquivo=nome, status="erro", erro=str(exc))


def coletar_arquivos(entradas: list[Path]) -> list[Path]:
    vistos: set[Path] = set()
    arquivos: list[Path] = []
    for entrada in entradas:
        if not entrada.exists():
            continue
        candidatos = (
            sorted(p for p in entrada.rglob("*") if p.is_file())
            if entrada.is_dir()
            else [entrada]
        )
        for caminho in candidatos:
            if caminho.suffix.lower() not in EXTENSOES_SUPORTADAS:
                continue
            resolvido = caminho.resolve()
            if resolvido not in vistos:
                vistos.add(resolvido)
                arquivos.append(caminho)
    return arquivos


def processar_lote(
    entradas: list[Path],
    *,
    usar_cache: bool = True,
    salvar_sqlite: bool = True,
    caminho_json: Path = CAMINHO_JSON_PADRAO,
    caminho_cache: Path = CAMINHO_CACHE_PADRAO,
) -> ResumoLote:
    arquivos = coletar_arquivos(entradas)
    itens = [
        processar_arquivo_bytes(
            arquivo.name,
            arquivo.read_bytes(),
            usar_cache=usar_cache,
            salvar_sqlite=salvar_sqlite,
            caminho_json=caminho_json,
            caminho_cache=caminho_cache,
        )
        for arquivo in arquivos
    ]
    return ResumoLote(
        total=len(itens),
        salvas=sum(1 for i in itens if i.status == "salva"),
        em_cache=sum(1 for i in itens if i.status == "cache"),
        erros=sum(1 for i in itens if i.status == "erro"),
        itens=itens,
    )
