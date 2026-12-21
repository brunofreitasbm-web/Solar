import csv
import io
import json
from pathlib import Path
from unittest.mock import patch

from solar.faturas import cli
from solar.faturas.armazenamento_mensal import (
    carregar_acumulado,
    exportar_csv,
    exportar_markdown,
    salvar_fatura_acumulada,
)
from solar.faturas.extracao import ResultadoExtracao
from solar.faturas.modelo import Fatura
from solar.faturas.parser_equatorial import interpretar
from solar.faturas.processador_lote import (
    coletar_arquivos,
    extrair_automatico,
    processar_arquivo_bytes,
    processar_lote,
)
from solar.faturas.validacao import validar_fatura


def _montar_texto_fatura(
    *,
    uc_formatada: str = "2.312.367.013-40",
    mes_ano: str = "01/2026",
    vencimento_br: str = "26/01/2026",
    total_br: str = "170,24",
    consumo_kwh: str = "122",
    injetado_kwh: str = "3.116",
) -> str:
    return f"""
2ª Via
GRUPO DE TENSÃO: B SUBGRUPO: B1 TIPO DE FORNECIMENTO: TRIFÁSICO
BRUNO PINTO FREITAS 13/12/2025 12/01/2026 30 15/02/2026
CPF: ***.352.68*-**
PR DO ATALAIA , 5 , CONDOMINIO CASA DE SAL
CEP: 68721-000 - SALINOPOLIS - SALINOPOLIS - PA NOTA FISCAL Nº 129948443
Consulte pela Chave de Acesso em:
{uc_formatada} https://dfe-portal.svrs.rs.gov.br/NFE/Consulta
Protocolo de autorização: 3152500017172071 -
{mes_ano} {vencimento_br} R$ {total_br} 12/01/2026 às 15:04:22
Períodos: Band. Tarif.: Amarela : 14/12 - 31/12 Vermelha : 01/01 - 12/01
Consumo (kWh) 95,06 1,255312 0,938450 7,46 22,67 119,33 PIS 120,34 1,3751 1,66
Consumo Compensado (kWh) 26,93 0,940587 0,703500 1,58 4,81 25,33 COFINS 120,34 6,3379 7,63
Parc. Inj. s/ Desc. - GD2 (kWh) 26,93 0,230598 0,175335 0,39 1,10 6,21
Benefício Tarifário Bruto SCEE 1,19 3,33 18,74
Benefício Tarifário Líquido SCEE -14,22
58108183 Consumo ATIVO TOTAL 209 331 1,00 {consumo_kwh} kWh
58108183 Energia Injetada ATIVO TOTAL 4.964 8.080 1,00 {injetado_kwh} kWh
"""


def test_extrair_automatico_txt_e_pdf():
    texto_jan = _montar_texto_fatura(mes_ano="01/2026", vencimento_br="26/01/2026", total_br="170,24")
    fatura_txt = extrair_automatico("conta_jan.txt", texto_jan.encode("utf-8"))
    assert fatura_txt.uc == "231236701340"
    assert fatura_txt.mes_ref == "2026-01"
    assert fatura_txt.total_rs == 170.24
    assert fatura_txt.arquivo == "conta_jan.txt"
    assert fatura_txt.origem == "lote"

    fatura_mock = interpretar(texto_jan)
    fatura_mock.arquivo = "conta_jan.pdf"
    with patch("solar.faturas.processador_lote.extracao.extrair", return_value=ResultadoExtracao(fatura_mock)) as mock_ext:
        fatura_pdf = extrair_automatico("conta_jan.pdf", b"%PDF-1.4 fake")
        mock_ext.assert_called_once_with("conta_jan.pdf", b"%PDF-1.4 fake")
    assert fatura_pdf.uc == "231236701340"
    assert fatura_pdf.mes_ref == "2026-01"
    assert fatura_pdf.origem == "lote"


def test_validacao_fatura_valida_e_alertas():
    fatura_ok = interpretar(_montar_texto_fatura(mes_ano="01/2026", vencimento_br="26/01/2026", total_br="170,24"))
    assert validar_fatura(fatura_ok) == []

    fatura_negativa = Fatura(
        uc="231236701340",
        mes_ref="2026-01",
        consumo_kwh=-10.0,
        injetado_kwh=-5.0,
        total_rs=-20.0,
        vencimento="2026-01-25",
    )
    alertas_neg = validar_fatura(fatura_negativa)
    campos_neg = {a.campo for a in alertas_neg if a.severidade == "erro"}
    assert {"total_rs", "consumo_kwh", "injetado_kwh"}.issubset(campos_neg)

    fatura_venc_distante = Fatura(
        uc="231236701340",
        mes_ref="2026-01",
        consumo_kwh=100.0,
        total_rs=120.0,
        vencimento="2026-05-15",
    )
    alertas_venc = validar_fatura(fatura_venc_distante)
    assert any(a.campo == "vencimento" and a.severidade == "aviso" for a in alertas_venc)

    fatura_soma_divergente = Fatura(
        uc="231236701340",
        mes_ref="2026-01",
        consumo_kwh=100.0,
        total_rs=200.0,
        vencimento="2026-01-25",
        consumo_rs=120.0,
        cip_rs=15.0,
    )
    alertas_soma = validar_fatura(fatura_soma_divergente)
    assert any(a.campo == "total_rs" and a.severidade == "aviso" for a in alertas_soma)


def test_armazenamento_multi_mes_e_upsert(tmp_path: Path):
    caminho_json = tmp_path / "faturas_acumuladas.json"
    f_jan = interpretar(_montar_texto_fatura(mes_ano="01/2026", vencimento_br="26/01/2026", total_br="170,24"))
    f_jan.arquivo = "jan.txt"
    f_fev = interpretar(_montar_texto_fatura(mes_ano="02/2026", vencimento_br="26/02/2026", total_br="210,50"))
    f_fev.arquivo = "fev.txt"

    salvar_fatura_acumulada(f_fev, caminho=caminho_json)
    salvar_fatura_acumulada(f_jan, caminho=caminho_json)

    dados = carregar_acumulado(caminho_json)
    assert list(dados.keys()) == ["2026-01", "2026-02"]
    assert dados["2026-01"][0]["valor"] == 170.24
    assert dados["2026-02"][0]["valor"] == 210.50

    f_jan_atualizada = interpretar(_montar_texto_fatura(mes_ano="01/2026", vencimento_br="26/01/2026", total_br="185,00"))
    f_jan_atualizada.arquivo = "jan_v2.txt"
    dados_pos_upsert = salvar_fatura_acumulada(f_jan_atualizada, caminho=caminho_json)

    assert len(dados_pos_upsert["2026-01"]) == 1
    assert dados_pos_upsert["2026-01"][0]["valor"] == 185.0
    assert dados_pos_upsert["2026-02"][0]["valor"] == 210.50


def test_cache_sha256_pula_segunda_execucao_e_forcar_reprocessa(tmp_path: Path):
    caminho_json = tmp_path / "acumulado.json"
    caminho_cache = tmp_path / "cache.json"
    conteudo = _montar_texto_fatura(mes_ano="01/2026", vencimento_br="26/01/2026", total_br="170,24").encode("utf-8")

    item1 = processar_arquivo_bytes(
        "jan.txt",
        conteudo,
        usar_cache=True,
        salvar_sqlite=False,
        caminho_json=caminho_json,
        caminho_cache=caminho_cache,
    )
    assert item1.status == "salva"

    item2 = processar_arquivo_bytes(
        "jan.txt",
        conteudo,
        usar_cache=True,
        salvar_sqlite=False,
        caminho_json=caminho_json,
        caminho_cache=caminho_cache,
    )
    assert item2.status == "cache"

    item3 = processar_arquivo_bytes(
        "jan.txt",
        conteudo,
        usar_cache=False,
        salvar_sqlite=False,
        caminho_json=caminho_json,
        caminho_cache=caminho_cache,
    )
    assert item3.status == "salva"


def test_exportar_markdown_e_csv(tmp_path: Path):
    caminho_json = tmp_path / "acumulado.json"
    f_jan = interpretar(_montar_texto_fatura(mes_ano="01/2026", vencimento_br="26/01/2026", total_br="100,00"))
    f_fev = interpretar(_montar_texto_fatura(mes_ano="02/2026", vencimento_br="26/02/2026", total_br="200,50"))
    salvar_fatura_acumulada(f_jan, caminho=caminho_json)
    dados = salvar_fatura_acumulada(f_fev, caminho=caminho_json)

    md = exportar_markdown(dados)
    assert "| Mês | UC | Valor (R$) |" in md
    assert "| 2026-01 |" in md
    assert "| 2026-02 |" in md
    assert "**300.50**" in md

    csv_txt = exportar_csv(dados)
    linhas = list(csv.DictReader(io.StringIO(csv_txt)))
    assert len(linhas) == 2
    assert linhas[0]["mes_ref"] == "2026-01"
    assert float(linhas[0]["valor"]) == 100.0
    assert linhas[1]["mes_ref"] == "2026-02"
    assert float(linhas[1]["valor"]) == 200.5


def test_processar_lote_e_cli(tmp_path: Path, capsys):
    pasta_faturas = tmp_path / "faturas"
    (pasta_faturas / "sub").mkdir(parents=True)
    arq_jan = pasta_faturas / "2026_01.txt"
    arq_fev = pasta_faturas / "sub" / "2026_02.txt"
    arq_ignorado = pasta_faturas / "notas.md"

    arq_jan.write_text(_montar_texto_fatura(mes_ano="01/2026", vencimento_br="26/01/2026", total_br="150,00"), encoding="utf-8")
    arq_fev.write_text(_montar_texto_fatura(mes_ano="02/2026", vencimento_br="26/02/2026", total_br="250,00"), encoding="utf-8")
    arq_ignorado.write_text("ignorar", encoding="utf-8")

    assert len(coletar_arquivos([pasta_faturas])) == 2

    json_db = tmp_path / "saida_db" / "faturas.json"
    relatorio_md = tmp_path / "relatorio.md"

    codigo = cli.main([
        "--pasta", str(pasta_faturas),
        "--formato", "markdown",
        "--saida", str(relatorio_md),
        "--json-db", str(json_db),
        "--sem-sqlite",
        "-v",
    ])
    assert codigo == 0
    stdout1 = capsys.readouterr().out
    assert "Salvas: 2" in stdout1
    assert "**400.00**" in relatorio_md.read_text(encoding="utf-8")

    # Segunda execução sem --forcar usa cache
    codigo_cache = cli.main([
        "--pasta", str(pasta_faturas),
        "--formato", "json",
        "--json-db", str(json_db),
        "--sem-sqlite",
    ])
    assert codigo_cache == 0
    stdout2 = capsys.readouterr().out
    assert "Cache: 2" in stdout2
    dados_lidos = json.loads(json_db.read_text(encoding="utf-8"))
    assert list(dados_lidos.keys()) == ["2026-01", "2026-02"]

    # Execução com --forcar reprocessa e salva todos os formatos em pasta
    pasta_relatorios = tmp_path / "relatorios_todos"
    codigo_forcar = cli.main([
        "--arquivos", str(arq_jan), str(arq_fev),
        "--formato", "todos",
        "--saida", str(pasta_relatorios),
        "--json-db", str(json_db),
        "--forcar",
        "--sem-sqlite",
    ])
    assert codigo_forcar == 0
    stdout3 = capsys.readouterr().out
    assert "Salvas: 2" in stdout3
    assert (pasta_relatorios / "faturas.md").exists()
    assert (pasta_relatorios / "faturas.csv").exists()
    assert (pasta_relatorios / "faturas.json").exists()

    # Pasta vazia retorna código 1
    pasta_vazia = tmp_path / "vazia"
    pasta_vazia.mkdir()
    assert cli.main(["--pasta", str(pasta_vazia), "--sem-sqlite"]) == 1
