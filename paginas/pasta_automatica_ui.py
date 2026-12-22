"""Aba "Pasta do Drive": mostra o que a leitura automática está fazendo e onde ela procura."""

from pathlib import Path

import streamlit as st

from paginas import ui
from solar.faturas import pasta_automatica as automatica, pendentes as fila


@st.fragment(run_every="3s")
def _situacao() -> None:
    atual = automatica.situacao
    if atual.em_andamento:
        st.progress(atual.lidos / max(atual.total, 1), text=f"Lendo faturas… {atual.lidos} de {atual.total}")
    elif atual.verificada_em is None:
        st.info("Preparando a primeira leitura…", icon=":material/hourglass_top:")
        return
    elif not atual.total:
        st.info("A pasta está vazia. Coloque os PDFs das faturas nela.", icon=":material/folder_open:")
    else:
        st.success(f"{atual.total} PDF(s) na pasta, conferidos às {atual.verificada_em:%H:%M}. "
                   "Fatura nova é lida em até 1 minuto.", icon=":material/check_circle:")
    col1, col2, col3 = st.columns(3)
    col1.metric("Salvas na última leitura", atual.salvas, border=True)
    col2.metric("Aguardando revisão", fila.contar(), border=True)
    col3.metric("Com erro", len(atual.erros), border=True)
    if atual.erros:
        with st.expander("Ver erros (tento de novo sozinho)"):
            for erro in atual.erros:
                st.error(erro, icon=":material/error:")


def _escolher_pasta(pasta: Path) -> None:
    caminho = st.text_input("Pasta das faturas no computador", value=str(pasta),
                            help=r"Com o Google Drive para computador, é algo como G:\Meu Drive\Faturas de Energia Equatorial")
    caminho = caminho.strip().strip('"')
    if st.button("Usar esta pasta", icon=":material/folder:", disabled=caminho == str(pasta)):
        if Path(caminho).is_dir():
            automatica.definir_pasta(caminho)
            ui.avisar("Pasta atualizada. Lendo as faturas.")
            st.rerun()
        st.error("Pasta não encontrada. Copie o caminho pela barra de endereço do Explorador de Arquivos.",
                 icon=":material/folder_off:")


def render() -> None:
    st.markdown("#### :material/sync: Leitura automática")
    st.caption("Jogue as faturas na pasta do Google Drive: enquanto o Solar estiver aberto, elas entram sozinhas.")
    pasta = automatica.pasta_faturas()
    if pasta.is_dir():
        _situacao()
        col_ler, col_painel = st.columns(2, vertical_alignment="center")
        col_ler.button("Ler a pasta agora", icon=":material/refresh:", on_click=automatica.verificar_agora)
        with col_painel:
            ui.link_para("dashboard", "Ver no Dashboard")
    else:
        st.error(f"Não encontrei a pasta {pasta}. Instale o Google Drive para computador, entre com sua conta "
                 "e informe abaixo o caminho da pasta.", icon=":material/folder_off:")
    _escolher_pasta(pasta)
