import csv
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile

from solar import config
from solar.faturas.modelo import Fatura
from solar.faturas.validacao import AlertaValidacao

CAMINHO_JSON_PADRAO = config.PASTA_DADOS / "faturas_acumuladas.json"
CAMINHO_CACHE_PADRAO = config.PASTA_DADOS / "cache_faturas.json"
CHAVE_SEM_MES = "sem-mes"

COLUNAS_CSV = (
    "mes_ref",
    "uc",
    "valor",
    "vencimento",
    "consumo_kwh",
    "injetado_kwh",
    "compensado_kwh",
    "saldo_creditos_kwh",
    "endereco",
    "arquivo",
    "alertas",
)


def hash_conteudo(conteudo: bytes) -> str:
    return hashlib.sha256(conteudo).hexdigest()


def _ler_json(caminho: Path, padrao: dict) -> dict:
    if not caminho.exists():
        return dict(padrao)
    texto = caminho.read_text(encoding="utf-8").strip()
    if not texto:
        return dict(padrao)
    return json.loads(texto)


def _gravar_json_atomico(caminho: Path, dados: dict) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_nome = tempfile.mkstemp(dir=caminho.parent, prefix=f".{caminho.stem}_", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as arq:
            json.dump(dados, arq, ensure_ascii=False, indent=2)
            arq.write("\n")
        os.replace(tmp_nome, caminho)
    except Exception:
        if os.path.exists(tmp_nome):
            os.unlink(tmp_nome)
        raise


def carregar_cache(caminho: Path = CAMINHO_CACHE_PADRAO) -> dict[str, dict]:
    return _ler_json(caminho, {})


def registrar_cache(digest: str, metadados: dict, caminho: Path = CAMINHO_CACHE_PADRAO) -> None:
    cache = carregar_cache(caminho)
    cache[digest] = metadados
    _gravar_json_atomico(caminho, cache)


def fatura_para_registro(
    fatura: Fatura,
    alertas: list[AlertaValidacao] | None = None,
) -> dict:
    return {
        "numero": fatura.uc,
        "uc": fatura.uc,
        "mes_ref": fatura.mes_ref,
        "valor": round(fatura.total_rs, 2),
        "vencimento": fatura.vencimento,
        "consumo_kwh": fatura.consumo_kwh,
        "injetado_kwh": fatura.injetado_kwh,
        "compensado_kwh": fatura.compensado_kwh,
        "saldo_creditos_kwh": fatura.saldo_creditos_kwh,
        "endereco": fatura.endereco,
        "arquivo": fatura.arquivo,
        "alertas": [a.mensagem for a in (alertas or [])],
    }


def carregar_acumulado(caminho: Path = CAMINHO_JSON_PADRAO) -> dict[str, list[dict]]:
    return _ler_json(caminho, {})


def _chave_upsert(registro: dict) -> tuple[str, str]:
    if registro.get("uc"):
        return ("uc", str(registro["uc"]))
    return ("arquivo", str(registro.get("arquivo", "")))


def salvar_fatura_acumulada(
    fatura: Fatura,
    alertas: list[AlertaValidacao] | None = None,
    caminho: Path = CAMINHO_JSON_PADRAO,
) -> dict[str, list[dict]]:
    acumulado = carregar_acumulado(caminho)
    chave_mes = fatura.mes_ref or CHAVE_SEM_MES
    registro = fatura_para_registro(fatura, alertas)
    chave_novo = _chave_upsert(registro)

    itens_mes = list(acumulado.get(chave_mes, []))
    substituido = False
    for idx, existente in enumerate(itens_mes):
        if _chave_upsert(existente) == chave_novo:
            itens_mes[idx] = registro
            substituido = True
            break
    if not substituido:
        itens_mes.append(registro)

    acumulado[chave_mes] = itens_mes
    ordenado = {mes: acumulado[mes] for mes in sorted(acumulado)}
    _gravar_json_atomico(caminho, ordenado)
    return ordenado


def _escapar_md(texto: str) -> str:
    return texto.replace("|", "\\|").replace("\n", " ")


def exportar_markdown(dados: dict[str, list[dict]]) -> str:
    linhas = [
        "| Mês | UC | Valor (R$) | Vencimento | Consumo (kWh) | Injetado (kWh) | Alertas |",
        "| --- | --- | ---: | --- | ---: | ---: | --- |",
    ]
    total_valor = 0.0
    total_consumo = 0.0
    total_injetado = 0.0

    for mes in sorted(dados):
        for item in dados[mes]:
            valor = float(item.get("valor", 0.0) or 0.0)
            consumo = float(item.get("consumo_kwh", 0.0) or 0.0)
            injetado = float(item.get("injetado_kwh", 0.0) or 0.0)
            total_valor += valor
            total_consumo += consumo
            total_injetado += injetado
            alertas_txt = _escapar_md("; ".join(item.get("alertas", []))) or "-"
            linhas.append(
                f"| {mes} | {item.get('uc', '') or '-'} | {valor:.2f} | "
                f"{item.get('vencimento', '') or '-'} | {consumo:.2f} | "
                f"{injetado:.2f} | {alertas_txt} |"
            )

    linhas.append(
        f"| **Total** | - | **{total_valor:.2f}** | - | "
        f"**{total_consumo:.2f}** | **{total_injetado:.2f}** | - |"
    )
    return "\n".join(linhas)


def exportar_csv(dados: dict[str, list[dict]]) -> str:
    buffer = io.StringIO()
    escritor = csv.DictWriter(buffer, fieldnames=COLUNAS_CSV, lineterminator="\n")
    escritor.writeheader()
    for mes in sorted(dados):
        for item in dados[mes]:
            linha = {col: item.get(col, "") for col in COLUNAS_CSV}
            linha["mes_ref"] = item.get("mes_ref") or mes
            linha["alertas"] = "; ".join(item.get("alertas", []))
            escritor.writerow(linha)
    return buffer.getvalue()
