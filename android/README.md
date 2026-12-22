# Solar ROI no celular (APK + Obtainium)

O app roda o Solar inteiro dentro do celular, sem computador. Os dados ficam no próprio aparelho.

## Instalar
1. No Obtainium, **Adicionar app** e cole `https://github.com/brunofreitasbm-web/Solar`.
2. Abra o Solar ROI. A abertura leva alguns segundos.

## Trazer os dados do computador
1. No Solar do PC: **Configurações → Backup → Baixar o backup mais recente** (arquivo `solar_….zip`).
2. Mande o arquivo para o celular (Drive, WhatsApp ou cabo).
3. No app, na primeira tela, escolha o arquivo e toque em **Trazer estes dados**.

Os dois não se sincronizam sozinhos. Para levar de um lado ao outro, repita o backup.

## O que muda no celular
- Sem **Geração dos loggers**: a coleta depende do PC ligado na rede da usina.
- O QR do Pix não é lido das faturas enviadas pelo celular (o código de barras é).
- Os dados somem se o app for desinstalado. Baixe um backup de vez em quando.

## Como é montado
`web/montar.py` baixa o Streamlit para navegador (stlite) e o Python (Pyodide), confere cada arquivo por sha256 e junta o
código do Solar. O Gradle roda o script a cada build (precisa do Python 3.14; defina `PYTHON` se não for o `python3`).

## Publicar
Todo push no `master` compila o APK, abre num emulador sem internet e só então publica a Release `v0.1.<número>`
(`.github/workflows/android.yml`). A chave `keystore/solar.jks` é fixa e pública, como no Plad.
