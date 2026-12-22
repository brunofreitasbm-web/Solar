"""Leva os dados de um aparelho para outro com o arquivo de backup: não há servidor nem conta no meio."""

import streamlit as st

from paginas import ui
from solar import backup


def receber_dados() -> None:
    arquivo = st.file_uploader("Arquivo de backup do Solar (.zip)", type=["zip"], key="transferencia_arquivo",
                               help="No outro aparelho: Configurações → Backup → Baixar o backup mais recente.")
    if arquivo is None:
        return
    st.warning("Os dados deste aparelho serão trocados pelos do arquivo.", icon=":material/warning:")
    if not st.button("Trazer estes dados", type="primary", icon=":material/download:", width="stretch"):
        return
    try:
        backup.restaurar_backup(arquivo)
    except backup.BackupInvalido as erro:
        st.error(str(erro), icon=":material/error:")
        return
    st.cache_data.clear()
    ui.avisar("Dados recebidos.")
    st.rerun()


def enviar_dados(pasta: str | None = None) -> None:
    try:
        existentes = backup.listar_backups(pasta)
    except OSError:  # a tela já avisa que a pasta configurada não existe
        return
    if existentes:
        st.download_button("Baixar o backup mais recente", data=existentes[0].read_bytes(), file_name=existentes[0].name,
                           mime="application/zip", icon=":material/save_alt:")
