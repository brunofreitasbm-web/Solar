from pathlib import Path

import streamlit as st

from paginas import pasta_automatica_ui, ui
from solar import config
from solar.faturas import pendentes as fila
from solar.faturas.armazenamento_mensal import (
    carregar_acumulado,
    exportar_csv,
    exportar_markdown,
)
from solar.faturas.processador_lote import ItemProcessado, processar_arquivo_bytes

EXTENSOES_FATURA = {".pdf", ".txt"}


def _executar_lote_direto(
    nome_bytes: list[tuple[str, bytes]],
    usar_cache: bool,
) -> list[ItemProcessado]:
    itens: list[ItemProcessado] = []
    barra = st.progress(0.0, text="Processando faturas…")
    total = len(nome_bytes)
    for i, (nome, conteudo) in enumerate(nome_bytes):
        barra.progress(i / total, text=f"Processando {nome} ({i + 1} de {total})…")
        item = processar_arquivo_bytes(
            nome,
            conteudo,
            usar_cache=usar_cache,
            salvar_sqlite=True,
        )
        itens.append(item)
    barra.empty()
    if any(it.status == "salva" for it in itens):
        st.cache_data.clear()
    return itens


def _exibir_resultado_direto(itens: list[ItemProcessado]) -> None:
    salvas = [it for it in itens if it.status == "salva"]
    em_cache = [it for it in itens if it.status == "cache"]
    erros = [it for it in itens if it.status == "erro"]
    alertas = [(it.arquivo, alerta) for it in itens for alerta in (it.alertas or [])]

    col1, col2, col3 = st.columns(3)
    col1.metric("Salvas agora", len(salvas), border=True)
    col2.metric("Já em cache", len(em_cache), border=True)
    col3.metric("Com erro", len(erros), border=True)

    if salvas:
        st.success(
            f"{len(salvas)} fatura(s) processada(s) e salva(s) direto no histórico.",
            icon=":material/check_circle:",
        )
        ui.link_para("dashboard", "Ver no Dashboard")
    if em_cache:
        st.info(
            f"{len(em_cache)} arquivo(s) já estavam no cache e foram pulados para evitar reprocessamento.",
            icon=":material/cached:",
        )
    if alertas:
        with st.expander(f"Alertas de validação ({len(alertas)})", expanded=True):
            for arquivo, alerta in alertas:
                st.warning(f"**{arquivo}**: {alerta}", icon=":material/warning:")
    if erros:
        with st.expander(f"Arquivos com erro ({len(erros)})", expanded=True):
            for it in erros:
                st.error(
                    f"**{it.arquivo}**: {it.erro or 'Não foi possível ler os dados da fatura.'}",
                    icon=":material/error:",
                )


def _secao_historico_acumulado(key_prefix: str) -> None:
    dados = carregar_acumulado()
    if not dados:
        st.caption("Nenhuma fatura acumulada ainda. Envie arquivos PDF ou TXT acima para gerar o histórico mensal.")
        return

    total_meses = len(dados)
    total_faturas = sum(len(lista) for lista in dados.values())
    md_texto = exportar_markdown(dados)
    csv_texto = exportar_csv(dados)

    with st.expander(
        f"Histórico mensal acumulado ({total_faturas} fatura(s) em {total_meses} mês(es))",
        expanded=False,
    ):
        col_md, col_csv = st.columns(2)
        col_md.download_button(
            "Baixar resumo (.md)",
            data=md_texto,
            file_name="faturas_acumuladas.md",
            mime="text/markdown",
            icon=":material/description:",
            key=f"{key_prefix}_dl_md",
            width="stretch",
        )
        col_csv.download_button(
            "Baixar tabela (.csv)",
            data=csv_texto,
            file_name="faturas_acumuladas.csv",
            mime="text/csv",
            icon=":material/table_view:",
            key=f"{key_prefix}_dl_csv",
            width="stretch",
        )
        st.markdown(md_texto)


def _aba_arquivos() -> None:
    st.markdown("#### :material/upload_file: Arrastar arquivos PDF ou TXT")
    st.caption("Fluxo direto: os arquivos são validados, salvos no banco e adicionados ao histórico mensal sem revisão manual.")

    usar_cache = not st.checkbox(
        "Ignorar cache e reprocessar arquivos já importados",
        value=False,
        key="upload_forcar_reprocessamento",
        help="Por padrão, arquivos idênticos já lidos são pulados automaticamente.",
    )

    arquivos = st.file_uploader(
        "Selecione ou arraste as faturas em PDF ou TXT",
        type=["pdf", "txt"],
        accept_multiple_files=True,
        help="Você pode enviar várias contas de energia de uma vez.",
    )

    if arquivos:
        chave_lote = (tuple((a.name, a.size) for a in arquivos), usar_cache)
        if st.session_state.get("upload_ultimo_lote_chave") != chave_lote:
            lote = [(a.name, a.read()) for a in arquivos]
            st.session_state["upload_ultimo_lote_itens"] = _executar_lote_direto(lote, usar_cache=usar_cache)
            st.session_state["upload_ultimo_lote_chave"] = chave_lote
        _exibir_resultado_direto(st.session_state["upload_ultimo_lote_itens"])
    else:
        st.caption("Solte seus arquivos PDF ou TXT acima para importar imediatamente.")

    st.divider()
    _secao_historico_acumulado(key_prefix="upload")


def _aba_pasta() -> None:
    st.markdown("#### :material/folder_open: Importar de outra pasta no computador")
    caminho = st.text_input(
        "Caminho completo da pasta",
        value=st.session_state.get("pasta_avulsa_ultimo_caminho", ""),
        placeholder=r"C:\Users\bruno\Downloads\Contas Energia",
        help="Lê todos os arquivos PDF e TXT dessa pasta e das subpastas.",
    )
    st.session_state["pasta_avulsa_ultimo_caminho"] = caminho
    pasta = Path(caminho.strip().strip('"')) if caminho.strip() else None
    if pasta and not pasta.is_dir():
        st.error("Pasta não encontrada. Verifique o caminho digitado.", icon=":material/folder_off:")

    usar_cache = not st.checkbox(
        "Ignorar cache e reprocessar arquivos já importados",
        value=False,
        key="pasta_forcar_reprocessamento",
        help="Por padrão, arquivos idênticos já processados são pulados.",
    )

    if st.button(
        "Importar PDFs e TXTs desta pasta",
        type="primary",
        icon=":material/folder:",
        disabled=not (pasta and pasta.is_dir()),
        width="stretch",
    ):
        encontrados = sorted(
            p for p in pasta.rglob("*")
            if p.is_file() and p.suffix.lower() in EXTENSOES_FATURA
        )
        if not encontrados:
            st.warning("Nenhum arquivo PDF ou TXT encontrado na pasta selecionada.", icon=":material/search_off:")
        else:
            st.caption(f"{len(encontrados)} arquivo(s) encontrado(s).")
            lote = [(str(p.relative_to(pasta)), p.read_bytes()) for p in encontrados]
            st.session_state["pasta_ultimo_lote_itens"] = _executar_lote_direto(lote, usar_cache=usar_cache)

    if st.session_state.get("pasta_ultimo_lote_itens"):
        _exibir_resultado_direto(st.session_state["pasta_ultimo_lote_itens"])

    st.divider()
    _secao_historico_acumulado(key_prefix="pasta")


def render() -> None:
    st.title("Enviar faturas")
    st.caption("Escolha os PDFs das contas de energia." if config.NO_CELULAR
               else "Arraste seus arquivos PDF/TXT ou importe de uma pasta no computador.")

    pendentes = fila.contar()
    if pendentes:
        st.info(
            f"Você tem {pendentes} fatura(s) aguardando revisão de leitura, de uma importação anterior.",
            icon=":material/fact_check:",
        )
        ui.link_para("revisar-leitura", f"Revisar {pendentes} fatura(s) agora")

    if config.NO_CELULAR:
        _aba_arquivos()
        return

    aba_drive, aba_upload, aba_pasta = st.tabs([
        ":material/sync: Pasta do Drive",
        ":material/upload_file: Arrastar arquivos",
        ":material/folder: Outra pasta",
    ], key="upload_aba_ativa")  # sem key, a aba volta pra 1ª a cada rerun e esconde o resultado do processamento

    with aba_drive:
        pasta_automatica_ui.render()
    with aba_upload:
        _aba_arquivos()
    with aba_pasta:
        _aba_pasta()
