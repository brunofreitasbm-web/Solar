"""Acesso do celular ao Solar que roda no PC: liga/desliga, código de acesso e endereços da máquina."""

import hmac
import os
import secrets
import socket
from collections.abc import Mapping

from solar.db import conexao

CHAVE_ATIVA, CHAVE_CODIGO = "rede_ativa", "rede_codigo"
COOKIE_CODIGO = "solar_codigo"
TAMANHO_CODIGO = 8
ALFABETO_CODIGO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # sem 0/O, 1/I/L: o código é digitado à mão
IPS_LOCAIS = frozenset({"127.0.0.1", "::1"})
HOSTS_LOCAIS = frozenset({"127.0.0.1", "localhost", "[::1]"})
# Endereços só usados para descobrir por qual interface a máquina sairia; nenhum pacote é enviado.
DESTINO_INTERNET, DESTINO_TAILSCALE = "8.8.8.8", "100.100.100.100"


def _ler(chave: str) -> str:
    with conexao() as con:
        linha = con.execute("SELECT valor FROM config WHERE chave = ?", (chave,)).fetchone()
    return linha["valor"] if linha else ""


def _gravar(chave: str, valor: str) -> None:
    with conexao() as con:
        con.execute("INSERT OR REPLACE INTO config (chave, valor) VALUES (?, ?)", (chave, valor))


def ativa() -> bool:
    return bool(os.environ.get("SOLAR_REDE")) or _ler(CHAVE_ATIVA) == "1"


def definir_ativa(ligada: bool) -> None:
    _gravar(CHAVE_ATIVA, "1" if ligada else "0")


def codigo() -> str:
    """Código atual; criado na primeira vez que alguém precisa dele."""
    return _ler(CHAVE_CODIGO) or trocar_codigo()


def trocar_codigo() -> str:
    novo = "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(TAMANHO_CODIGO))
    _gravar(CHAVE_CODIGO, novo)
    return novo


def codigo_confere(informado: str) -> bool:
    return hmac.compare_digest(informado.strip().upper().encode(), codigo().encode())


def _ip_de_saida(destino: str) -> str | None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect((destino, 80))
            return s.getsockname()[0]
        except OSError:
            return None


def enderecos() -> list[str]:
    """IPs deste PC, o da rede de casa primeiro e o do Tailscale (se houver) depois."""
    achados = (_ip_de_saida(DESTINO_INTERNET), _ip_de_saida(DESTINO_TAILSCALE))
    return [ip for ip in dict.fromkeys(achados) if ip and ip not in IPS_LOCAIS]


def _nome_do_host(host: str) -> str:
    return host if host.endswith("]") else host.rsplit(":", 1)[0]


def e_este_pc(ip: str | None, host: str) -> bool:
    """Exige IP e Host locais: um túnel ou proxy no próprio PC chega com IP local e Host de fora."""
    return (ip is None or ip in IPS_LOCAIS) and _nome_do_host(host).lower() in HOSTS_LOCAIS


def liberado(ip: str | None, host: str, cookies: Mapping[str, str]) -> bool:
    return e_este_pc(ip, host) or codigo_confere(cookies.get(COOKIE_CODIGO, ""))
