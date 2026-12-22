"""Vigia a pasta das faturas (sincronizada pelo Google Drive para computador) e lê o que for novo."""

import threading
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from pathlib import Path

from solar import config, configuracoes, telegram
from solar.faturas import extracao, pendentes, repositorio
from solar.faturas.armazenamento_mensal import (
    CAMINHO_CACHE_PADRAO as CAMINHO_CACHE,
    CAMINHO_JSON_PADRAO as CAMINHO_JSON,
    carregar_cache,
    hash_conteudo,
    registrar_cache,
    salvar_fatura_acumulada,
)
from solar.faturas.modelo import Fatura
from solar.faturas.validacao import validar_fatura

INTERVALO_S = 60


@dataclass
class Situacao:
    total: int = 0
    lidos: int = 0
    salvas: int = 0
    para_revisar: int = 0
    erros: list[str] = field(default_factory=list)
    em_andamento: bool = False
    verificada_em: datetime | None = None


situacao = Situacao()
_vistos: dict[Path, tuple[float, int]] = {}
_trava = threading.Lock()
_acordar = threading.Event()
_thread: threading.Thread | None = None


def pasta_faturas() -> Path:
    configurada = configuracoes.carregar().pasta_faturas
    if configurada:
        return Path(configurada)
    encontrada = next((p for p in config.PASTAS_DRIVE_CONHECIDAS if p.is_dir()), None)
    return encontrada or config.PASTA_GOOGLE_DRIVE


def definir_pasta(caminho: str) -> None:
    configuracoes.salvar(replace(configuracoes.carregar(), pasta_faturas=caminho))
    _acordar.set()


def _guardar(fatura: Fatura) -> None:
    repositorio.salvar(fatura)
    salvar_fatura_acumulada(fatura, validar_fatura(fatura), caminho=CAMINHO_JSON)
    # Conta antiga não vira aviso: mandar o Pix de uma fatura já vencida convida a pagar de novo.
    if fatura.vencimento >= date.today().isoformat():
        telegram.notificar_fatura(fatura)


def _importar(nome: str, conteudo: bytes, resumo: Situacao) -> None:
    digest = hash_conteudo(conteudo)
    if digest in carregar_cache(CAMINHO_CACHE):
        return
    resultado = extracao.extrair(nome, conteudo)
    fatura = resultado.fatura
    fatura.origem = "lote"
    if fatura.campos_faltando or resultado.aviso:
        pendentes.adicionar(resultado)
        resumo.para_revisar += 1
    else:
        _guardar(fatura)
        resumo.salvas += 1
    registrar_cache(digest, {"arquivo": nome, "uc": fatura.uc, "mes_ref": fatura.mes_ref}, caminho=CAMINHO_CACHE)


def _ler_se_mudou(arquivo: Path, origem: Path, resumo: Situacao) -> None:
    nome = str(arquivo.relative_to(origem))
    try:
        estado = arquivo.stat()
        assinatura = (estado.st_mtime, estado.st_size)
        if _vistos.get(arquivo) != assinatura:
            _importar(nome, arquivo.read_bytes(), resumo)
            _vistos[arquivo] = assinatura
    except Exception as erro:  # um PDF com problema não pode travar os outros 150
        resumo.erros.append(f"{nome}: {erro}")


def sincronizar(origem: Path, ao_avancar: Callable[[], None] | None = None) -> Situacao:
    """Lê os PDFs novos da pasta e das subpastas. O que falhar é tentado de novo na próxima vez."""
    global situacao
    with _trava:
        arquivos = sorted(p for p in origem.rglob("*") if p.suffix.lower() == ".pdf" and p.is_file())
        resumo = situacao = Situacao(total=len(arquivos), em_andamento=True)
        try:
            for arquivo in arquivos:
                _ler_se_mudou(arquivo, origem, resumo)
                resumo.lidos += 1
                if ao_avancar:
                    ao_avancar()
        finally:
            resumo.em_andamento = False
            resumo.verificada_em = datetime.now()
    return resumo


def _laco() -> None:
    while True:
        _acordar.clear()
        try:
            origem = pasta_faturas()
            if origem.is_dir():
                sincronizar(origem)
        except Exception as erro:  # a vigilância não pode morrer; o erro aparece na tela
            situacao.erros = [str(erro)]
        _acordar.wait(INTERVALO_S)


def iniciar() -> None:
    global _thread
    if _thread is None or not _thread.is_alive():
        _thread = threading.Thread(target=_laco, name="pasta-faturas", daemon=True)
        _thread.start()


def verificar_agora() -> None:
    _acordar.set()
