"""Autenticação de sessão para a implantação privada do CONTROLE MESTRE.

A autenticação é ativada explicitamente por CM_REQUIRE_AUTH=1. Senhas e
segredos são fornecidos somente pelo ambiente do serviço, nunca pelo Git.
As sessões ficam em memória; reiniciar o processo invalida todos os logins.
"""
from __future__ import annotations

import os
import secrets
import threading
import time
from collections import defaultdict, deque
from http.cookies import SimpleCookie

SESSION_COOKIE = "cm_session"
CSRF_COOKIE = "cm_csrf"
DEFAULT_TTL = 7 * 24 * 60 * 60
MAX_LOGIN_ATTEMPTS = 8
LOGIN_WINDOW = 15 * 60

_lock = threading.RLock()
_sessions: dict[str, dict] = {}
_attempts: dict[str, deque] = defaultdict(deque)


def _truthy(value: str | None) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def enabled() -> bool:
    return _truthy(os.environ.get("CM_REQUIRE_AUTH")) or bool(os.environ.get("CM_AUTH_PASSWORD"))


def validate_config() -> None:
    if not enabled():
        return
    username = os.environ.get("CM_AUTH_USERNAME", "")
    password = os.environ.get("CM_AUTH_PASSWORD", "")
    if len(username) < 3:
        raise RuntimeError("Configure CM_AUTH_USERNAME (mínimo de 3 caracteres).")
    if len(password) < 16:
        raise RuntimeError("Configure CM_AUTH_PASSWORD com pelo menos 16 caracteres.")
    if _truthy(os.environ.get("CM_REQUIRE_AUTH")) and not password:
        raise RuntimeError("CM_REQUIRE_AUTH está ativo, mas CM_AUTH_PASSWORD não foi configurada.")


def cookie_secure() -> bool:
    return _truthy(os.environ.get("CM_COOKIE_SECURE"))


def session_ttl() -> int:
    try:
        value = int(os.environ.get("CM_SESSION_TTL_SECONDS", str(DEFAULT_TTL)))
    except ValueError:
        value = DEFAULT_TTL
    return max(900, min(value, 30 * 24 * 60 * 60))


def _cookies(header: str) -> SimpleCookie:
    jar = SimpleCookie()
    try:
        jar.load(header or "")
    except Exception:
        return SimpleCookie()
    return jar


def credentials_valid(username: str, password: str) -> bool:
    import hmac

    expected_user = os.environ.get("CM_AUTH_USERNAME", "")
    expected_password = os.environ.get("CM_AUTH_PASSWORD", "")
    return (
        bool(expected_user and expected_password)
        and hmac.compare_digest(str(username).encode('utf-8'), expected_user.encode('utf-8'))
        and hmac.compare_digest(str(password).encode('utf-8'), expected_password.encode('utf-8'))
    )


def login_allowed(client_ip: str) -> bool:
    now = time.monotonic()
    with _lock:
        bucket = _attempts[str(client_ip)]
        while bucket and now - bucket[0] > LOGIN_WINDOW:
            bucket.popleft()
        return len(bucket) < MAX_LOGIN_ATTEMPTS


def record_failed_login(client_ip: str) -> None:
    now = time.monotonic()
    with _lock:
        bucket = _attempts[str(client_ip)]
        while bucket and now - bucket[0] > LOGIN_WINDOW:
            bucket.popleft()
        bucket.append(now)


def clear_failed_logins(client_ip: str) -> None:
    with _lock:
        _attempts.pop(str(client_ip), None)


def create_session() -> tuple[str, str, int]:
    token = secrets.token_urlsafe(36)
    csrf = secrets.token_urlsafe(32)
    ttl = session_ttl()
    with _lock:
        now = time.time()
        expired = [key for key, value in _sessions.items() if value["expires"] <= now]
        for key in expired:
            _sessions.pop(key, None)
        _sessions[token] = {"csrf": csrf, "expires": now + ttl}
    return token, csrf, ttl


def get_session(cookie_header: str) -> dict | None:
    jar = _cookies(cookie_header)
    morsel = jar.get(SESSION_COOKIE)
    if morsel is None:
        return None
    token = morsel.value
    now = time.time()
    with _lock:
        value = _sessions.get(token)
        if not value:
            return None
        if value["expires"] <= now:
            _sessions.pop(token, None)
            return None
        return {"token": token, "csrf": value["csrf"], "expires": value["expires"]}


def csrf_valid(session: dict, header_token: str, cookie_header: str) -> bool:
    import hmac

    jar = _cookies(cookie_header)
    morsel = jar.get(CSRF_COOKIE)
    if not morsel or not header_token:
        return False
    expected = str(session.get("csrf", ""))
    return (
        bool(expected)
        and hmac.compare_digest(str(morsel.value).encode('utf-8'), expected.encode('utf-8'))
        and hmac.compare_digest(str(header_token).encode('utf-8'), expected.encode('utf-8'))
    )


def cookie_headers(token: str, csrf: str, ttl: int) -> list[str]:
    secure = "; Secure" if cookie_secure() else ""
    return [
        f"{SESSION_COOKIE}={token}; Path=/; Max-Age={ttl}; HttpOnly; SameSite=Strict{secure}",
        f"{CSRF_COOKIE}={csrf}; Path=/; Max-Age={ttl}; SameSite=Strict{secure}",
    ]


def clear_session(cookie_header: str) -> list[str]:
    jar = _cookies(cookie_header)
    morsel = jar.get(SESSION_COOKIE)
    if morsel:
        with _lock:
            _sessions.pop(morsel.value, None)
    secure = "; Secure" if cookie_secure() else ""
    return [
        f"{SESSION_COOKIE}=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict{secure}",
        f"{CSRF_COOKIE}=; Path=/; Max-Age=0; SameSite=Strict{secure}",
    ]


def reset_for_tests() -> None:
    with _lock:
        _sessions.clear()
        _attempts.clear()
