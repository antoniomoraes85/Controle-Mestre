"""Acesso opcional via Tailscale Serve. O servidor continua restrito ao loopback."""
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
from pathlib import Path
from http.server import ThreadingHTTPServer

import web_auth
from web_server import AppHandler


class MobileHandler(AppHandler):
    def _request_scheme(self):
        return 'https'

    def _allowed_host(self):
        return self.headers.get('Host','').lower() in self.server.mobile_hosts


def mobile_server(dns):
    if not re.fullmatch(r'[a-z0-9.-]+\.ts\.net', dns):
        raise ValueError('Nome da rede privada inválido.')
    web_auth.validate_config()
    if not web_auth.enabled() or not web_auth.cookie_secure():
        raise ValueError('Login privado e cookie seguro obrigatórios.')
    srv = ThreadingHTTPServer(('127.0.0.1', 0), MobileHandler)
    srv.mobile_hosts = {dns, dns+':8443'}
    return srv


def main():
    exe = shutil.which('tailscale') or str(Path(os.environ.get('ProgramFiles',''))/'Tailscale'/'tailscale.exe')
    if not Path(exe).is_file():
        raise RuntimeError('Instale o Tailscale no PC e celular e entre na mesma rede privada. https://tailscale.com/download')
    status = json.loads(subprocess.check_output([exe,'status','--json']))
    if status.get('BackendState') != 'Running':
        raise RuntimeError('Abra o Tailscale e conecte o computador.')
    dns = status['Self']['DNSName'].rstrip('.').lower()
    existing = json.loads(subprocess.check_output([exe,'serve','status','--json'])) or {}
    if '8443' in existing.get('TCP',{}) or any(existing.get('AllowFunnel',{}).values()):
        raise RuntimeError('A porta privada está ocupada ou o Funnel está ativo. Nenhuma configuração foi alterada.')
    password = secrets.token_urlsafe(18)
    os.environ.update(CM_REQUIRE_AUTH='1', CM_COOKIE_SECURE='1',
                      CM_AUTH_USERNAME='estudo', CM_AUTH_PASSWORD=password)
    from backup_manager import make_backup
    from core import DB_PATH
    if not DB_PATH.is_file():
        raise RuntimeError('Primeiro abra a instalação local.')
    make_backup(DB_PATH, DB_PATH.parent/'backups')
    srv = mobile_server(dns)
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    try:
        print(f'Abra no celular https://{dns}:8443')
        print('Usuário estudo | Senha válida enquanto esta janela permanecer aberta', password)
        print('Use Ctrl+C para encerrar o acesso móvel. Não compartilhe a senha.',flush=True)
        return subprocess.call([exe,'serve','--https=8443',f'http://127.0.0.1:{srv.server_port}'])
    finally:
        srv.shutdown()
        srv.server_close()


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        print('Acesso móvel indisponível.',error)
        raise SystemExit(1)
