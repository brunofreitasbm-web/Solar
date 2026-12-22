# Solar ROI

App local (Streamlit) para ler as contas de energia da Equatorial Pará, calcular a economia
real das usinas, o ROI e o efeito do financiamento, e apoiar decisões (quitar, ampliar, ratear).

## Rodando

Abra pelo atalho **Solar ROI** da Área de Trabalho (criado por `criar_atalho.bat`) ou clique em
`dist\SolarROI\SolarROI.exe`. Ele abre como um programa comum: tela de abertura, janela do app e,
ao fechar a janela, o servidor desliga sozinho. Clicar de novo com o app aberto só traz a janela
de volta.

Para rodar pelo código:

```
.venv\Scripts\activate   # ou: python -m venv .venv && pip install -r requirements.txt
python run_app.py
```

Para regerar o executável depois de mexer no código:

```
build_exe.bat
```

Os dados ficam só no seu PC: `data/solar.db` e `data/pdfs/` (fora do git). Opcional:
`ANTHROPIC_API_KEY` no `.env` ativa a leitura por IA para faturas que o parser não entende.
Se algo der errado ao abrir, o motivo fica em `data/solar_app.log`.

## Faturas pelo Google Drive

Instale o [Google Drive para computador](https://www.google.com/drive/download/) e jogue os PDFs na pasta
`Faturas de Energia Equatorial`. Com o Solar aberto, cada fatura nova entra em até 1 minuto; a que vier
incompleta vai para **Revisar leitura**. Se a pasta não for encontrada sozinha, informe o caminho em
**Enviar faturas → Pasta do Drive**. Não funciona no app de celular.

## No celular

Há um app Android que roda o Solar no próprio celular e se atualiza pelo Obtainium: veja [android/README.md](android/README.md).

## Páginas

| Página | Para quê |
|---|---|
| Enviar faturas | Leitura automática da pasta do Google Drive; também aceita arrastar PDFs ou apontar outra pasta. |
| Revisar leitura | Confirma/corrige só as faturas com campo faltando. |
| Unidades | Quais são geradoras, kWp, coordenadas, data do pedido de conexão. |
| Dashboard | Economia, ROI, payback e equilíbrio previstos (com Fio B escalonado), financiamento, créditos. |
| Composição da conta | Da conta sem usina até a conta real; quanto é Fio B, benefício, iluminação pública. |
| Rateio de créditos | Percentuais sugeridos por usina para zerar consumo descoberto e crédito parado. |
| Simulador | Quitação antecipada (juros × CDI) e ampliação da usina (VPL, TIR, payback). |
| Nova usina | Usina em instalação: ficha técnica, geração esperada, destino da energia e retorno antes da 1ª fatura; vincula a UC quando ela chegar. |
| Vencimentos | Próximos vencimentos, lembretes `.ics` para o calendário e custo dos atrasos. |
| Configurações | Investimento, financiamento, tributos, tarifa ANEEL do dia, Telegram e backup. |

## Como a economia é calculada

Economia = valor da energia compensada pela tarifa cheia − (Fio B + benefício tarifário SCEE
que a fatura ainda cobra). A linha "Benefício Tarifário Líquido" sozinha **não** é a economia.
Iluminação pública, multa, bandeira e custo de disponibilidade existem com ou sem usina.

A projeção calibra tarifa, Fio B (60% hoje, 100% em 2029), sazonalidade (medida por usina e
ancorada na irradiação NASA) e degradação nas próprias faturas.

## Testes

```
.venv\Scripts\python -m pytest
```
