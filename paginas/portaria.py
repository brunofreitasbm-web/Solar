"""Barra quem abre o app de outro aparelho sem o código. No próprio PC nada aparece."""

import streamlit as st

from solar import rede

CHAVE_LIBERADO = "_acesso_liberado"


def exigir_acesso() -> None:
    if st.session_state.get(CHAVE_LIBERADO):
        return
    if rede.liberado(st.context.ip_address, st.context.headers.get("Host", ""), st.context.cookies):
        st.session_state[CHAVE_LIBERADO] = True
        return
    _pedir_codigo()
    st.stop()


def _pedir_codigo() -> None:
    st.title("Solar ROI")
    st.markdown("Digite o código de acesso. Ele está no computador, em **Configurações → Celular**.")
    with st.form("acesso"):
        informado = st.text_input("Código de acesso", max_chars=rede.TAMANHO_CODIGO, autocomplete="off")
        if not st.form_submit_button("Entrar no Solar", type="primary", width="stretch"):
            return
    if rede.codigo_confere(informado):
        st.session_state[CHAVE_LIBERADO] = True
        st.rerun()
    st.error("Código incorreto. Confira no computador, em Configurações → Celular.", icon=":material/lock:")
