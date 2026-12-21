import re
from typing import AsyncIterator

from solar.equatorial_cursor import definir_rotulo, mover_e_clicar

URL_HOME = "https://agenciavirtual.equatorialenergia.com.br/Home/"
URL_SEGUNDA_VIA = "https://agenciavirtual.equatorialenergia.com.br/SegundaVia/"
SELETOR_CARTAO = ".card-imovel"
SELETOR_APELIDO = ".card-imovel--apelido"
SELETOR_CABECALHO_UNIDADE = ".cabecalhoPagina-contrato"
SELETOR_CONTA = ".conta-segundavia"
SELETOR_BAIXAR = "button.btn-download-segundavia"
ESPERA_LISTA_MS = 40000
ESPERA_PDF_MS = 25000
TENTATIVAS_SELECAO = 2

_RE_VALOR = re.compile(r"R\$\s*([\d.]+,\d{2})")
_RE_MES = re.compile(r"([A-Za-zçÇãÃ]+)\s+(\d{4})")
_RE_UC = re.compile(r"Unidade consumidora\s*([\d.\-]+)")


async def _abrir_home(page) -> None:
    await page.goto(URL_HOME, timeout=45000)
    await page.wait_for_selector(SELETOR_CARTAO, timeout=ESPERA_LISTA_MS)
    await page.wait_for_timeout(2000)
    await page.mouse.wheel(0, 8000)
    await page.wait_for_timeout(1500)


async def contar_unidades(page) -> int:
    await _abrir_home(page)
    return await page.locator(SELETOR_CARTAO).count()


async def _selecionar_e_abrir_contas(page, indice: int) -> tuple[str, str, bool]:
    await _abrir_home(page)
    cartao = page.locator(SELETOR_CARTAO).nth(indice)
    apelido = " ".join((await cartao.locator(SELETOR_APELIDO).first.inner_text()).split())
    uc = _RE_UC.search(" ".join((await cartao.inner_text()).split()))
    numero = uc.group(1) if uc else apelido
    await definir_rotulo(page, apelido)
    await mover_e_clicar(page, cartao.get_by_text("Selecionar", exact=True).first)
    await page.wait_for_timeout(3000)
    await page.goto(URL_SEGUNDA_VIA, timeout=45000)
    await definir_rotulo(page, apelido)
    try:
        await page.wait_for_selector(SELETOR_CONTA, timeout=ESPERA_LISTA_MS)
        await page.wait_for_selector(SELETOR_CABECALHO_UNIDADE, timeout=ESPERA_LISTA_MS)
    except Exception:
        return apelido, numero, False
    cabecalho = " ".join((await page.locator(SELETOR_CABECALHO_UNIDADE).first.inner_text()).split())
    return apelido, numero, apelido in cabecalho


async def abrir_unidade(page, indice: int) -> tuple[str, str, bool]:
    """Seleciona a unidade na Home e abre as contas dela.

    Retorna (apelido, número da unidade, abriu a unidade certa). A conferência pelo cabeçalho evita
    baixar contas de uma unidade e registrá-las como se fossem de outra.
    """
    for _ in range(TENTATIVAS_SELECAO):
        apelido, numero, ok = await _selecionar_e_abrir_contas(page, indice)
        if ok:
            return apelido, numero, True
    return apelido, numero, False


def identificar_conta(unidade: str, texto_conta: str) -> str:
    """Chave estável da conta (unidade + mês + valor), sem o status que muda de Vencida para Paga."""
    valor = _RE_VALOR.search(texto_conta)
    mes = _RE_MES.search(texto_conta)
    return "|".join([unidade, mes.group(0) if mes else "", valor.group(1) if valor else ""])


async def contas_da_unidade(page, passo: int = 1, resto: int = 0) -> AsyncIterator[tuple[str, object]]:
    """Gera (texto da conta, botão de baixar) das contas cujo índice deixa `resto` ao dividir por `passo`.

    Vários trabalhadores usam o mesmo `passo` com restos diferentes para repartir as contas da unidade.
    """
    contas = page.locator(SELETOR_CONTA)
    for i in range(resto, await contas.count(), passo):
        conta = contas.nth(i)
        botao = conta.locator(SELETOR_BAIXAR)
        if await botao.count():
            yield " ".join((await conta.inner_text()).split()), botao.first


async def abrir_contas_da_unidade_ja_escolhida(page, apelido: str) -> bool:
    """Abre as contas na página (outra janela) da unidade que o portal já tem selecionada na sessão."""
    await page.goto(URL_SEGUNDA_VIA, timeout=45000)
    await definir_rotulo(page, apelido)
    try:
        await page.wait_for_selector(SELETOR_CONTA, timeout=ESPERA_LISTA_MS)
        await page.wait_for_selector(SELETOR_CABECALHO_UNIDADE, timeout=ESPERA_LISTA_MS)
    except Exception:
        return False
    cabecalho = " ".join((await page.locator(SELETOR_CABECALHO_UNIDADE).first.inner_text()).split())
    return apelido in cabecalho
