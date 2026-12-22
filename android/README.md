# Solar ROI no celular (APK + Obtainium)

O app abre no celular o Solar que está rodando no PC, com os mesmos dados. O PC precisa estar ligado, com o Solar aberto
(pode minimizar).

## Instalar (uma vez)
1. No PC: **Configurações → Celular → Permitir acesso pelo celular**. Feche e abra o Solar; se o Windows perguntar, permita
   redes privadas.
2. No celular, instale o Obtainium: `github.com/ImranR98/Obtainium`, aba Releases.
3. **Adicionar app** e cole `https://github.com/brunofreitasbm-web/Solar`. Toque em **Adicionar** e depois em **Instalar**.
4. Nas configurações do Obtainium, ligue a verificação e as **atualizações em segundo plano**. No Android 12 ou mais novo, ele
   costuma atualizar sem perguntar os apps que ele mesmo instalou.
5. Abra o Solar ROI e digite o endereço e o código que aparecem no PC.

Para mudar o endereço ou o código: segure o ícone do app e toque em **Trocar conexão**.

## Fora de casa
Instale o Tailscale no PC e no celular, com a mesma conta. A aba Celular passa a mostrar também o endereço `100.x.x.x`, que
funciona de qualquer lugar. Não abra a porta no roteador: a conexão é http, sem criptografia.

## Publicar
Todo push no `master` gera o APK e uma Release `v0.1.<número>` (`.github/workflows/android.yml`). A chave `keystore/solar.jks`
é fixa e pública, como no Plad.
