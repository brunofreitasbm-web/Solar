# Atualização Automática e Processamento de Faturas

Guia operacional para compilar, distribuir e atualizar o **Solar ROI** e processar faturas da Equatorial (PDF/TXT) via interface ou linha de comando.

---

## 1. Requisitos de ambiente

| Cenário | Sistema Operacional | Requisitos |
| --- | --- | --- |
| App desktop + build de `.exe` | Windows 10 ou 11 (64 bits) | Python 3.12+, pip, PyInstaller (instalado no `.venv`). Git é opcional no cliente final e recomendado para desenvolvimento. |
| Uso via `iniciar_solar.bat` | Windows 10 ou 11 | Python 3.12+ no PATH (`Add Python to PATH`). Git opcional para fallback de `git pull`. |
| CLI de faturas / Streamlit | Windows, Linux ou macOS | Python 3.12+ e dependências de `requirements.txt`. |

Para preparar o ambiente local manualmente:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

---

## 2. Compilação e distribuição dos executáveis

### 2.1 Executável de atualização (`SolarAtualizador.exe`)

O atualizador baixa a versão mais recente da branch `master` (ou da última GitHub Release), sincroniza dependências e abre o app sem exigir terminal.

1. Certifique-se de que o `.venv` já existe (rode `iniciar_solar.bat` uma vez, se necessário).
2. Execute `build_atualizador.bat` na raiz do projeto.
3. O PyInstaller compila `atualizar_solar.py` usando `SolarAtualizador.spec` e gera:
   ```text
   dist\SolarAtualizador.exe
   ```
4. Distribua `dist\SolarAtualizador.exe` junto da pasta do aplicativo no computador do usuário.

### 2.2 Executável principal do aplicativo (`SolarROI.exe`)

1. Execute `build_exe.bat` na raiz do projeto.
2. O script preserva automaticamente `dist\SolarROI\data` e `dist\SolarROI\backups` antes da compilação e restaura ao final.
3. O resultado fica em:
   ```text
   dist\SolarROI\SolarROI.exe
   ```
4. O script também copia `.env` (se existir) e atualiza o atalho **Solar ROI** na Área de Trabalho via `criar_atalho.ps1`.

### 2.3 Execução diária via `iniciar_solar.bat`

Ao abrir `iniciar_solar.bat`:
- Se o `.venv` já existir, executa `.venv\Scripts\python.exe -m solar.atualizador` silenciosamente (com fallback para `git pull --ff-only origin master` se necessário).
- Se estiver sem internet, ignora a etapa de atualização sem travar e inicia a versão local imediatamente.
- Abre o aplicativo com `pythonw.exe run_app.py`.

---

## 3. CI/CD automático no GitHub

O workflow `.github/workflows/release-exe.yml` automatiza validação, empacotamento e entrega a cada `git push` na branch `master`:

1. **Testes**: instala as dependências e executa a suíte `pytest`. Se algum teste falhar, o build é interrompido.
2. **Build Windows (`windows-latest`)**: compila `SolarAtualizador.exe` (via `SolarAtualizador.spec`) e o pacote do aplicativo (`SolarROI.spec`).
3. **GitHub Release**: publica automaticamente uma nova release anexando os executáveis gerados.
4. **Auto-update no cliente**: ao rodar `SolarAtualizador.exe` ou `iniciar_solar.bat` (`python -m solar.atualizador`), o cliente verifica se há versão mais nova publicada, atualiza os arquivos locais e abre o app atualizado.

---

## 4. Processamento de faturas via CLI Python

O módulo `solar.faturas.cli` processa pastas inteiras de faturas em **PDF** e **TXT** diretamente pelo terminal, salvando no histórico acumulado JSON e sincronizando com o SQLite.

### Exemplos de uso

```bash
# Processa todos os PDFs e TXTs da pasta e exibe resumo em Markdown
python -m solar.faturas.cli --pasta "C:\Users\bruno\Downloads\Faturas" --formato markdown

# Gera saída em CSV (ideal para abrir no Excel/Sheets)
python -m solar.faturas.cli --pasta "./faturas" --formato csv

# Gera saída em JSON
python -m solar.faturas.cli --pasta "./faturas" --formato json

# Exporta todos os formatos de uma vez (markdown, csv e json)
python -m solar.faturas.cli --pasta "./faturas" --formato todos

# Ignora o cache SHA-256 e reprocessa todos os arquivos com log detalhado
python -m solar.faturas.cli --pasta "./faturas" --formato todos --forcar --verbose
```

### Cache SHA-256 e validação automática

- **Cache SHA-256**: antes de extrair texto ou rodar parser, o processador calcula o hash SHA-256 do conteúdo do arquivo. Arquivos já processados anteriormente são marcados com status `cache` e pulados em milissegundos. Use `--forcar` (ou marque *Ignorar cache* na interface) para reler mesmo assim.
- **Validação automática**: cada fatura extraída passa por verificações de consistência (valores, datas, UC e leitura). Divergências geram **alertas** exibidos no terminal (`--verbose`) e na tela **Enviar faturas**, sem descartar silenciosamente o arquivo.

---

## 5. Estrutura do armazenamento local acumulado

Os dados processados são gravados em dois locais complementares dentro de `data/`:

### 5.1 Histórico mensal em JSON (`data/faturas_acumuladas.json`)

Agrupa as faturas por mês de referência no formato `{"AAAA-MM": [...]}`:

```json
{
  "2026-03": [
    {
      "arquivo": "fatura_mar_2026.pdf",
      "uc": "1234567890",
      "referencia": "2026-03",
      "vencimento": "2026-04-10",
      "consumo_kwh": 420.0,
      "energia_injetada_kwh": 380.0,
      "valor_total": 118.45,
      "creditos_kwh": 150.0,
      "alertas": []
    }
  ],
  "2026-04": [
    {
      "arquivo": "fatura_abr_2026.txt",
      "uc": "1234567890",
      "referencia": "2026-04",
      "vencimento": "2026-05-10",
      "consumo_kwh": 410.0,
      "energia_injetada_kwh": 405.0,
      "valor_total": 96.20,
      "creditos_kwh": 145.0,
      "alertas": []
    }
  ]
}
```

A partir desse arquivo, a interface (**Enviar faturas → Histórico mensal acumulado**) e a CLI geram exportações sob demanda em **Markdown** (`.md`) e **CSV** (`.csv`).

### 5.2 Sincronização com SQLite (`data/solar.db`)

Sempre que `salvar_sqlite=True` (padrão na interface e na CLI), cada fatura válida também é gravada/atualizada na tabela de faturas de `data/solar.db`. Assim, o **Dashboard**, os gráficos de ROI e os relatórios refletem imediatamente as novas faturas sem passo extra.
