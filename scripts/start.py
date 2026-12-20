"""Run a local demonstration from the repository root. All listeners stay on loopback."""
import argparse
from contextlib import contextmanager
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from threading import Thread
import time
from urllib.request import build_opener, ProxyHandler
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
BACKEND, FRONTEND = ROOT / 'backend', ROOT / 'frontend'
VENV = BACKEND / '.venv'
WINDOWS = os.name == 'nt'
PYTHON = VENV / ('Scripts/python.exe' if WINDOWS else 'bin/python')
VITE = FRONTEND / 'node_modules/vite/bin/vite.js'
HIDDEN = subprocess.CREATE_NO_WINDOW if WINDOWS else 0
HOST = '127.0.0.1'
LOCAL_HTTP = build_opener(ProxyHandler({}))


def require_tool(name):
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f'缺少 {name}，请检查 Python、Node.js 及 npm 安装。')
    return path


def run(command, cwd=ROOT):
    subprocess.run(command, cwd=cwd, check=True, creationflags=HIDDEN)


def prepare():
    if sys.version_info < (3, 11):
        raise RuntimeError('需要 Python 3.11 或更高版本。')
    if not (ROOT / '.env').is_file() and not (os.environ.get('MYSQL_HOST') or os.environ.get('DATABASE_URL')):
        raise RuntimeError('首次启动请按 .env.example 配置数据库、登录凭据与密钥。')
    if not PYTHON.is_file():
        print('创建项目 Python 环境…', flush=True)
        run([sys.executable, '-m', 'venv', str(VENV)])
    if Path(sys.prefix).resolve() != VENV.resolve():
        return subprocess.call([str(PYTHON), '-X', 'utf8', str(Path(__file__).resolve()), *sys.argv[1:]], cwd=ROOT)
    needs_install = False
    for line in (BACKEND / 'requirements.txt').read_text('utf8').splitlines():
        if '==' not in line or line.startswith('#'):
            continue
        requirement, pinned = line.strip().split('==', 1)
        try:
            if version(requirement.split('[')[0]) != pinned:
                needs_install = True
        except PackageNotFoundError:
            needs_install = True
    if needs_install:
        print('同步项目 Python 依赖…', flush=True)
        run([str(PYTHON), '-m', 'pip', 'install', '-r', 'requirements.txt'], BACKEND)
    if not VITE.is_file():
        print('安装前端依赖…', flush=True)
        run([require_tool('npm.cmd' if WINDOWS else 'npm'), 'ci'], FRONTEND)
    return None


def port(value):
    if not 1 <= int(value) <= 65535:
        raise RuntimeError('端口范围为 1 至 65535。')
    return int(value)


def available(number):
    with socket.socket() as probe:
        try:
            probe.bind((HOST, number))
        except OSError:
            raise RuntimeError(f'本机端口 {number} 已被使用。可用 --web-port 或 --api-port 指定其他端口。') from None


def local_models(settings):
    if not WINDOWS:
        return
    specs = [('asr', 'tmp/qwen-asr-runtime/Scripts/python.exe', settings.speech_provider == 'qwen_local'),
             ('tts', 'tmp/qwen-tts-runtime/Scripts/python.exe', settings.tts_provider == 'qwen_local'),
             ('decision', 'tmp/llama-runtime/llama-server.exe', bool(settings.decision_intent_url))]
    for name, exe, enabled in specs:
        if not enabled:
            continue
        if not (ROOT / exe).is_file():
            print(f'可选服务 {name} 缺少本机运行环境，详见 scripts/qwen-local.ps1。')
            continue
        try:
            run([require_tool('powershell.exe'), '-NoProfile', '-File', 'scripts/qwen-local.ps1',
                 '-Action', 'Start', '-Kind', name])
        except subprocess.CalledProcessError:
            print(f'可选服务 {name} 未能启动，请检查本机模型环境。')


@contextmanager
def backend(api_port):
    import uvicorn
    from app.main import app
    server = uvicorn.Server(uvicorn.Config(app, host=HOST, port=api_port, access_log=False, log_level='warning'))
    thread = Thread(target=server.run, name='api', daemon=True)
    thread.start()
    try:
        yield thread
    finally:
        server.should_exit = True
        thread.join(timeout=12)


@contextmanager
def frontend(node, web_port, api_url):
    proc = subprocess.Popen([node, str(VITE), '--host', HOST, '--port', str(web_port), '--strictPort'],
                            cwd=FRONTEND, env={**os.environ, 'VITE_API_BASE_URL': api_url}, creationflags=HIDDEN)
    try:
        yield proc
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=6)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def wait_for(url, alive, *, check_db=False):
    until = time.monotonic()+90
    while time.monotonic() < until:
        if not alive():
            break
        try:
            with LOCAL_HTTP.open(url, timeout=3) as response:
                if check_db and json.load(response).get('status') != 'healthy':
                    raise RuntimeError('数据库未就绪，请检查本机数据库服务和 .env 配置。')
                return
        except OSError:
            time.sleep(.4)
    raise RuntimeError('服务未就绪，请查看启动窗口中的错误提示。')


def main():
    parser = argparse.ArgumentParser(description='智演安巷本机工作台')
    parser.add_argument('--web-port', type=port)
    parser.add_argument('--api-port', type=port)
    parser.add_argument('--no-open', action='store_true', help='不自动打开浏览器')
    parser.add_argument('--no-models', action='store_true', help='不启动本机千问服务')
    parser.add_argument('--smoke', action='store_true', help='通过启动和健康检查后退出')
    args = parser.parse_args()
    node = require_tool('node')
    status = prepare()
    if status is not None:
        return status
    from dotenv import dotenv_values
    env = {**dotenv_values(ROOT / '.env'), **os.environ}
    web_port = args.web_port or port(env.get('FRONTEND_PORT') or 5173)
    api_port = args.api_port or port(env.get('BACKEND_PORT') or 8000)
    if web_port == api_port:
        raise RuntimeError('前端与后端需要分开使用端口。')
    available(web_port)
    available(api_port)
    web = f'http://{HOST}:{web_port}'
    os.chdir(BACKEND)
    sys.path.insert(0, str(BACKEND))
    from app.core.config import get_settings
    settings = get_settings()
    if settings.app_env != 'development':
        raise RuntimeError('一键启动仅供本机开发和演示，正式部署请使用项目部署方式。')
    if web not in settings.cors_origins.split(','):
        os.environ['CORS_ORIGINS'] = settings.cors_origins + ',' + web
        get_settings.cache_clear()
        settings = get_settings()
    if not args.no_models:
        local_models(settings)
    api = f'http://{HOST}:{api_port}{settings.api_prefix}'
    print('正在检查数据库并启动工作台…', flush=True)
    with backend(api_port) as worker:
        wait_for(api + '/health', worker.is_alive, check_db=True)
        with frontend(node, web_port, api) as vite:
            wait_for(web, lambda: vite.poll() is None)
            print(f'工作台已就绪  {web}    API  {api}', flush=True)
            if args.smoke:
                return 0
            if not args.no_open:
                webbrowser.open(web)
            print('按 Ctrl+C 退出工作台。千问独立服务可用 scripts/qwen-local.ps1 -Action Stop 关闭。')
            while worker.is_alive() and vite.poll() is None:
                time.sleep(.75)
            raise RuntimeError('工作台进程提前退出。')


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print('工作台已停止。')
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1) from None
    except Exception as exc:
        print(f'启动失败，请检查运行环境和本地配置（{type(exc).__name__}）。', file=sys.stderr)
        raise SystemExit(1) from None
