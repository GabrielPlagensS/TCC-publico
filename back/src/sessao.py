"""Acesso local de um único operador, mantido apenas na memória da API."""
import math
import secrets
import time

INATIVIDADE = 30 * 60
BLOQUEIO = 60
LIMITE = 5


class Sessao:
    """Chamadas serializadas no loop assíncrono da API, sem múltiplos workers."""

    def __init__(self, ao_sair, relogio=time.monotonic):
        self.chave = secrets.token_urlsafe(32)
        self.agora = relogio
        self.ao_sair = ao_sair
        self.token = None
        self.prazo = self.bloqueio = self.falhas = 0

    def entrar(self, cabecalho):
        agora = self.agora()
        if agora < self.bloqueio:
            return None, math.ceil(self.bloqueio - agora)
        if not secrets.compare_digest(cabecalho.encode(), f"Bearer {self.chave}".encode()):
            self.falhas += 1
            if self.falhas >= LIMITE:
                self.falhas = 0
                self.bloqueio = agora + BLOQUEIO
                return None, BLOQUEIO
            return None, 0
        self.falhas = 0
        self.sair()
        self.token = secrets.token_urlsafe(32)
        self.prazo = agora + INATIVIDADE
        return self.token, 0

    def sair(self):
        if self.token:
            self.token = None
            self.ao_sair()

    def expirar(self):
        if self.agora() >= self.prazo:
            self.sair()

    def validar(self, cabecalho, atividade=False):
        self.expirar()
        if not self.token or not secrets.compare_digest(
            cabecalho.encode(), f"Bearer {self.token}".encode()
        ):
            return False
        if atividade:
            self.prazo = self.agora() + INATIVIDADE
        return True
