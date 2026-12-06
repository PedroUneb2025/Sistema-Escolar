import math
import threading
import time
from collections import deque


class LimitadorPedidos:
    """Janela deslizante: no máximo N pedidos por e-mail e M por IP em `janela` segundos."""

    MAX_CHAVES = 10_000

    def __init__(self, max_email=3, max_ip=10, janela=900, relogio=time.monotonic):
        self.max_email, self.max_ip, self.janela, self._agora = max_email, max_ip, janela, relogio
        self._email: dict[str, deque] = {}
        self._ip: dict[str, deque] = {}
        self._lock = threading.Lock()

    def _podar(self, tabela: dict, chave: str, agora: float) -> deque:
        fila = tabela.setdefault(chave, deque())
        while fila and agora - fila[0] >= self.janela:
            fila.popleft()
        return fila

    def registrar(self, email: str, ip: str) -> int:
        """Conta o pedido. Devolve 0 se passou, ou os segundos de espera se estourou o limite."""
        email = email.strip().lower()
        with self._lock:
            agora = self._agora()
            if len(self._email) > self.MAX_CHAVES or len(self._ip) > self.MAX_CHAVES:
                self._email.clear()
                self._ip.clear()
            f_email = self._podar(self._email, email, agora)
            f_ip = self._podar(self._ip, ip, agora)
            espera = 0.0
            if len(f_email) >= self.max_email:
                espera = max(espera, f_email[0] + self.janela - agora)
            if len(f_ip) >= self.max_ip:
                espera = max(espera, f_ip[0] + self.janela - agora)
            if espera > 0:
                return max(1, math.ceil(espera))
            f_email.append(agora)
            f_ip.append(agora)
            return 0

    def limpar(self) -> None:
        with self._lock:
            self._email.clear()
            self._ip.clear()


limitador_pedidos = LimitadorPedidos()