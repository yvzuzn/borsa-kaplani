"""Ortak test ayarları.

Testler internete çıkmamalı (CLAUDE.md kuralı). Aşağıdaki otomatik fikstür
soket bağlantılarını engeller; bir test yanlışlıkla ağa çıkmaya çalışırsa
hemen ve anlaşılır biçimde başarısız olur.
"""
import socket

import pytest


class AgErisimiEngellendi(RuntimeError):
    pass


@pytest.fixture(autouse=True)
def _agi_engelle(monkeypatch):
    def engelle(*args, **kwargs):
        raise AgErisimiEngellendi("Testlerde ağ erişimi yasak; yfinance'ı mock'layın.")

    monkeypatch.setattr(socket.socket, "connect", engelle)
    monkeypatch.setattr(socket, "create_connection", engelle)
