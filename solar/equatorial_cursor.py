import json

CORES = ("#e63946", "#1d7be0", "#2a9d8f", "#f4a100", "#7b2cbf")
TAMANHO_SETA = 44
PASSOS_MOVIMENTO = 22
PAUSA_ANTES_DO_CLIQUE_MS = 180

_SCRIPT = """
(() => {
  const COR = __COR__, TAM = __TAM__, CHAVE = '__cursor_robo_estado';
  const ler = () => { try { return JSON.parse(sessionStorage.getItem(CHAVE)) || {}; } catch (e) { return {}; } };
  const gravar = (e) => { try { sessionStorage.setItem(CHAVE, JSON.stringify(e)); } catch (_) {} };
  let seta, rotulo;
  function montar() {
    if (seta && seta.isConnected) return;
    seta = document.createElement('div');
    seta.setAttribute('aria-hidden', 'true');
    seta.style.cssText = 'position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;';
    seta.innerHTML = '<svg width="' + TAM + '" height="' + TAM + '" viewBox="0 0 24 24" style="display:block;filter:drop-shadow(0 2px 3px rgba(0,0,0,.5))">'
      + '<path d="M4 2 L4 19 L8.5 14.6 L11.6 21.5 L14.4 20.3 L11.4 13.6 L17.5 13.6 Z" fill="' + COR + '" stroke="#fff" stroke-width="1.5" stroke-linejoin="round"/></svg>'
      + '<span style="position:absolute;left:' + TAM * 0.6 + 'px;top:' + TAM * 0.75 + 'px;background:' + COR
      + ';color:#fff;font:600 13px system-ui,sans-serif;padding:2px 8px;border-radius:10px;white-space:nowrap;box-shadow:0 1px 4px rgba(0,0,0,.4)"></span>';
    rotulo = seta.querySelector('span');
    document.documentElement.appendChild(seta);
    const e = ler();
    posicionar(e.x || 40, e.y || 40);
    definirRotulo(e.rotulo || '');
  }
  function posicionar(x, y) {
    seta.style.transform = 'translate(' + (x - TAM * 4 / 24) + 'px,' + (y - TAM * 2 / 24) + 'px)';
  }
  function definirRotulo(texto) {
    rotulo.textContent = texto;
    rotulo.style.display = texto ? 'block' : 'none';
  }
  window.__definirRotuloCursor = (texto) => { montar(); definirRotulo(texto); gravar({ ...ler(), rotulo: texto }); };
  document.addEventListener('mousemove', (ev) => {
    montar();
    posicionar(ev.clientX, ev.clientY);
    gravar({ ...ler(), x: ev.clientX, y: ev.clientY });
  }, true);
  new MutationObserver(montar).observe(document, { childList: true, subtree: false });
  if (document.readyState !== 'loading') montar(); else document.addEventListener('DOMContentLoaded', montar);
})();
"""


def script_cursor(cor: str) -> str:
    return _SCRIPT.replace("__COR__", json.dumps(cor)).replace("__TAM__", str(TAMANHO_SETA))


async def definir_rotulo(page, texto: str) -> None:
    await page.evaluate("t => window.__definirRotuloCursor && window.__definirRotuloCursor(t)", texto)


async def mover_e_clicar(page, alvo, timeout_ms: int = 8000) -> None:
    """Desliza a seta até o elemento e só então clica, para dar para acompanhar o que o robô faz."""
    await alvo.scroll_into_view_if_needed(timeout=timeout_ms)
    caixa = await alvo.bounding_box()
    if caixa:
        await page.mouse.move(caixa["x"] + caixa["width"] / 2, caixa["y"] + caixa["height"] / 2, steps=PASSOS_MOVIMENTO)
        await page.wait_for_timeout(PAUSA_ANTES_DO_CLIQUE_MS)
    await alvo.click(timeout=timeout_ms)
