"""Substituto vazio: o pdfplumber importa o pypdfium2 ao carregar, mas só o usa para desenhar páginas.

A biblioteca real é binária e não roda no navegador. Sem ela, o texto da fatura é lido normalmente e só o QR do Pix fica de fora.
"""
