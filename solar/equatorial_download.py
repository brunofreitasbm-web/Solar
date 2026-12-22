import asyncio
import shutil
import time
from pathlib import Path
from typing import Callable

from solar import config
from solar import equatorial_portal as portal
from solar.equatorial_cursor import CORES, mover_e_clicar, script_cursor
from solar.faturas.baixadas import FaturasConhecidas
from solar.faturas.pasta_automatica import pasta_faturas

PASTA_PERFIL = config.PASTA_DADOS / "perfil_equatorial"

MAX_TRABALHADORES = 3
ESCALA_JANELA = 0.5
LARGURA_JANELA = 520
ALTURA_JANELA = 760
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

Avisar = Callable[[str], None]


class _Execucao:
    def __init__(self, conhecidas: FaturasConhecidas, pasta: Path, avisar: Avisar) -> None:
        self.conhecidas = conhecidas
        self.pasta = pasta
        self.avisar = avisar
        self.novas: list[Path] = []
        self.repetidas = 0
        self.falhas = 0


async def _baixar_clicando(page, gatilho) -> tuple[bytes, str] | None:
    try:
        async with page.expect_download(timeout=portal.ESPERA_PDF_MS) as info:
            await mover_e_clicar(page, gatilho)
        download = await info.value
        return Path(await download.path()).read_bytes(), download.suggested_filename
    except Exception:
        return None


def _guardar(execucao: _Execucao, nome: str, conteudo: bytes) -> Path:
    nome = execucao.conhecidas.nome_livre(nome)
    caminho = execucao.pasta / nome
    caminho.write_bytes(conteudo)
    execucao.conhecidas.registrar(nome, conteudo)
    try:
        destino = pasta_faturas()
        destino.mkdir(parents=True, exist_ok=True)
        shutil.copy2(caminho, destino / nome)
    except OSError:
        pass
    return caminho


async def _baixar_contas(page, numero_uc: str, execucao: _Execucao, passo: int, resto: int) -> None:
    async for texto, botao in portal.contas_da_unidade(page, passo, resto):
        chave = portal.identificar_conta(numero_uc, texto)
        if execucao.conhecidas.conta_ja_baixada(chave):
            execucao.repetidas += 1
            continue
        baixado = await _baixar_clicando(page, botao)
        if baixado is None:
            execucao.falhas += 1
            continue
        conteudo, nome = baixado
        execucao.conhecidas.marcar_conta(chave)
        if execucao.conhecidas.ja_existe(conteudo):
            execucao.repetidas += 1
            continue
        caminho = _guardar(execucao, nome or f"fatura_equatorial_{int(time.time())}.pdf", conteudo)
        execucao.novas.append(caminho)
        execucao.avisar(f"Nova fatura: {caminho.name}")


async def _ajudante_baixa(page, apelido: str, numero: str, execucao: _Execucao, passo: int, resto: int) -> None:
    if await portal.abrir_contas_da_unidade_ja_escolhida(page, apelido):
        await _baixar_contas(page, numero, execucao, passo, resto)
    else:
        execucao.falhas += 1


async def _abrir_janela_extra(contexto, pagina_base, posicao: int):
    """Janela separada (popup) na mesma sessão, para o cursor de cada trabalhador ficar visível."""
    recursos = f"popup=yes,width={LARGURA_JANELA},height={ALTURA_JANELA},left={posicao * (LARGURA_JANELA - 8)},top=0"
    async with contexto.expect_page() as info:
        await pagina_base.evaluate("r => window.open('about:blank', '_blank', r)", recursos)
    pagina = await info.value
    await pagina.add_init_script(script_cursor(CORES[posicao % len(CORES)]))
    return pagina


async def _abrir_contexto(p, headless: bool):
    """Mesmo perfil do login: o portal só deixa escolher a unidade num navegador com histórico de uso normal."""
    PASTA_PERFIL.mkdir(parents=True, exist_ok=True)
    return await p.chromium.launch_persistent_context(
        user_data_dir=str(PASTA_PERFIL),
        channel="chrome",
        headless=headless,
        accept_downloads=True,
        user_agent=USER_AGENT,
        no_viewport=True,
        args=[
            "--window-position=0,0",
            f"--window-size={LARGURA_JANELA},{ALTURA_JANELA}",
            f"--force-device-scale-factor={ESCALA_JANELA}",
            "--no-default-browser-check",
        ],
    )


async def _processar_unidade(contexto, principal, extras: list, indice: int, total: int, execucao: _Execucao) -> None:
    apelido, numero, abriu = await portal.abrir_unidade(principal, indice)
    execucao.avisar(f"Unidade {indice + 1} de {total}: {apelido}")
    if not abriu:
        execucao.avisar(f"Não consegui abrir as contas de {apelido}; pulando.")
        return
    paginas = [principal, *extras]
    tarefas = [
        _baixar_contas(principal, numero, execucao, len(paginas), 0),
        *(_ajudante_baixa(pg, apelido, numero, execucao, len(paginas), resto) for resto, pg in enumerate(extras, start=1)),
    ]
    await asyncio.gather(*tarefas)


async def baixar_faturas(pasta: Path, arquivo_contas: Path, avisar: Avisar, headless: bool) -> list[Path]:
    """Percorre as unidades uma por vez e reparte as contas de cada unidade entre janelas simultâneas.

    O portal guarda no servidor qual unidade está escolhida na sessão, então duas unidades ao mesmo
    tempo se atropelam. As contas de uma mesma unidade, não: cada download pede a fatura pelo número.
    """
    from playwright.async_api import async_playwright

    execucao = _Execucao(FaturasConhecidas([pasta, pasta_faturas()], arquivo_contas), pasta, avisar)
    async with async_playwright() as p:
        contexto = await _abrir_contexto(p, headless)
        try:
            principal = contexto.pages[0] if contexto.pages else await contexto.new_page()
            await principal.add_init_script(script_cursor(CORES[0]))
            total = await portal.contar_unidades(principal)
            extras = [await _abrir_janela_extra(contexto, principal, pos) for pos in range(1, MAX_TRABALHADORES)]
            avisar(f"{total} unidade(s), {1 + len(extras)} janela(s) baixando as contas de cada unidade ao mesmo tempo.")
            for indice in range(total):
                try:
                    await _processar_unidade(contexto, principal, extras, indice, total, execucao)
                except Exception as erro:
                    execucao.falhas += 1
                    avisar(f"Erro na unidade {indice + 1}: {str(erro)[:80]}")
        finally:
            await contexto.close()
    avisar(
        f"{len(execucao.novas)} nova(s), {execucao.repetidas} já baixada(s) antes"
        + (f", {execucao.falhas} sem download." if execucao.falhas else ".")
    )
    return execucao.novas
