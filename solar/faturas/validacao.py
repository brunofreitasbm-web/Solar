from dataclasses import dataclass
from datetime import date
import re

from solar.faturas.modelo import CAMPOS_OBRIGATORIOS, Fatura

TOLERANCIA_SOMA_RS = 0.50
DIAS_MAX_DISTANCIA_VENCIMENTO = 60
RE_MES_REF = re.compile(r"^(20\d{2})-(0[1-9]|1[0-2])$")
RE_DATA_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")

COMPONENTES_FINANCEIROS = (
    "consumo_rs",
    "fio_b_rs",
    "beneficio_rs",
    "bandeira_rs",
    "cip_rs",
    "multa_rs",
    "juros_rs",
    "outros_rs",
)


@dataclass
class AlertaValidacao:
    campo: str
    mensagem: str
    severidade: str = "aviso"


def _validar_obrigatorios(fatura: Fatura) -> list[AlertaValidacao]:
    faltando = set(fatura.campos_faltando)
    if not fatura.uc:
        faltando.add("uc")
    if not fatura.mes_ref:
        faltando.add("mes_ref")
    if fatura.consumo_kwh is None:
        faltando.add("consumo_kwh")
    if fatura.total_rs is None:
        faltando.add("total_rs")

    return [
        AlertaValidacao(
            campo=campo,
            mensagem=f"Campo obrigatório ausente: {campo}.",
            severidade="erro",
        )
        for campo in CAMPOS_OBRIGATORIOS
        if campo in faltando
    ]


def _validar_negativos(fatura: Fatura) -> list[AlertaValidacao]:
    alertas: list[AlertaValidacao] = []
    campos = (
        ("total_rs", fatura.total_rs, "Valor total negativo"),
        ("consumo_kwh", fatura.consumo_kwh, "Consumo negativo"),
        ("injetado_kwh", fatura.injetado_kwh, "Energia injetada negativa"),
    )
    for campo, valor, descricao in campos:
        if valor is not None and valor < 0:
            alertas.append(
                AlertaValidacao(
                    campo=campo,
                    mensagem=f"{descricao}: {valor}.",
                    severidade="erro",
                )
            )
    return alertas


def _validar_datas(fatura: Fatura) -> list[AlertaValidacao]:
    alertas: list[AlertaValidacao] = []
    data_ref: date | None = None

    if fatura.mes_ref:
        correspondencia = RE_MES_REF.match(fatura.mes_ref)
        if not correspondencia:
            alertas.append(
                AlertaValidacao(
                    campo="mes_ref",
                    mensagem=f"Formato inválido para mês de referência: '{fatura.mes_ref}' (esperado AAAA-MM).",
                    severidade="erro",
                )
            )
        else:
            ano, mes = int(correspondencia.group(1)), int(correspondencia.group(2))
            data_ref = date(ano, mes, 15)

    if fatura.vencimento:
        data_venc = _parse_data_iso(fatura.vencimento)
        if data_venc is None:
            alertas.append(
                AlertaValidacao(
                    campo="vencimento",
                    mensagem=f"Formato inválido para vencimento: '{fatura.vencimento}' (esperado AAAA-MM-DD).",
                    severidade="erro",
                )
            )
        elif data_ref is not None:
            distancia = abs((data_venc - data_ref).days)
            if distancia > DIAS_MAX_DISTANCIA_VENCIMENTO:
                alertas.append(
                    AlertaValidacao(
                        campo="vencimento",
                        mensagem=(
                            f"Vencimento ({fatura.vencimento}) está a {distancia} dias "
                            f"do mês de referência ({fatura.mes_ref})."
                        ),
                        severidade="aviso",
                    )
                )

    return alertas


def _parse_data_iso(texto: str) -> date | None:
    if not RE_DATA_ISO.match(texto):
        return None
    try:
        return date.fromisoformat(texto)
    except ValueError:
        return None


def _validar_soma_componentes(fatura: Fatura) -> list[AlertaValidacao]:
    valores = [getattr(fatura, campo) for campo in COMPONENTES_FINANCEIROS]
    presentes = [v for v in valores if v is not None]
    if not presentes or fatura.total_rs is None:
        return []

    soma = round(sum(presentes), 2)
    diferenca = abs(soma - fatura.total_rs)
    if diferenca > TOLERANCIA_SOMA_RS:
        return [
            AlertaValidacao(
                campo="total_rs",
                mensagem=(
                    f"Soma dos componentes (R$ {soma:.2f}) diverge do total "
                    f"(R$ {fatura.total_rs:.2f}) em R$ {diferenca:.2f}."
                ),
                severidade="aviso",
            )
        ]
    return []


def validar_fatura(fatura: Fatura) -> list[AlertaValidacao]:
    alertas: list[AlertaValidacao] = []
    alertas.extend(_validar_obrigatorios(fatura))
    alertas.extend(_validar_negativos(fatura))
    alertas.extend(_validar_datas(fatura))
    alertas.extend(_validar_soma_componentes(fatura))
    return alertas
