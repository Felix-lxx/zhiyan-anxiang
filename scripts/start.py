"""Run a local demonstration from the repository root. All listeners stay on loopback."""
import argparse
from contextlib import contextmanager
import hashlib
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


def windows_browser():
    """Resolve the selected browser without waiting on the Windows URL handler."""
    import winreg

    choice = r'Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice'
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, choice) as key:
            prog_id = winreg.QueryValueEx(key, 'ProgId')[0].lower()
    except OSError:
        return None
    for prefix, exe in (('chromehtml', 'chrome.exe'), ('msedgehtm', 'msedge.exe'),
                        ('firefoxurl', 'firefox.exe')):
        if not prog_id.startswith(prefix):
            continue
        key = rf'Software\Microsoft\Windows\CurrentVersion\App Paths\{exe}'
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                path = Path(winreg.QueryValue(hive, key).strip('"'))
                if path.is_absolute() and path.is_file():
                    return path
            except OSError:
                continue
    return None


def open_workbench(web):
    """Launch only after both services are ready, including on a second double click."""
    print(f'正在打开浏览器  {web}', flush=True)
    if WINDOWS:
        try:
            browser = windows_browser()
            if browser:
                subprocess.Popen([str(browser), web], cwd=browser.parent, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
        except OSError:
            pass
    try:
        if webbrowser.open(web):
            return
    except (OSError, webbrowser.Error):
        pass
    print(f'未能自动打开浏览器，请手动访问 {web}', flush=True)


def prepare():
    if sys.version_info < (3, 11):
        raise RuntimeError('需要 Python 3.11 或更高版本。')
    if not (ROOT / '.env').is_file() and not (os.environ.get('MYSQL_HOST') or os.environ.get('DATABASE_URL')):
        raise RuntimeError('首次启动请按 .env.example 配置数据库、登录凭据与密钥。')
    if Path(sys.prefix).resolve() != VENV.resolve():
        if os.environ.get('ZHIYAN_VENV_LAUNCH') == str(VENV):
            raise RuntimeError('Python 虚拟环境无法激活，请检查 backend/.venv/pyvenv.cfg。')
        try:
            working = PYTHON.is_file() and subprocess.run(
                [str(PYTHON), '-c', 'import sys;sys.exit(sys.version_info < (3,11))'],
                creationflags=HIDDEN, capture_output=True, timeout=15).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            working = False
        if not working:
            print('正在建立项目 Python 环境…', flush=True)
            # No --clear. Preserve an existing site-packages directory on relocation.
            run([sys.executable, '-m', 'venv', str(VENV)])
        return subprocess.call([str(PYTHON), '-X', 'utf8', '-u', str(Path(__file__).resolve()), *sys.argv[1:]],
                               cwd=ROOT, env={**os.environ, 'ZHIYAN_VENV_LAUNCH': str(VENV)})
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


def choose_port(preferred, label, explicit, exclude=None):
    """Respect explicit ports. A double click may use the next free loopback port."""
    for number in range(preferred, min(65536, preferred + (1 if explicit else 64))):
        if number == exclude:
            continue
        with socket.socket() as probe:
            if WINDOWS:
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                probe.bind((HOST, number))
            except OSError:
                continue
        if number != preferred:
            print(f'{label}默认端口 {preferred} 不可用，本次使用 {number}。', flush=True)
        return number
    raise RuntimeError(f'{label}端口 {preferred} 不可用。请用 --web-port 或 --api-port 指定空闲端口。')


def _lock(handle):
    # The OS releases this lock even if the console was forcibly closed.
    handle.seek(0)
    try:
        if WINDOWS:
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


@contextmanager
def workspace(env, web_port, api_port, prefix, args):
    # Do not open another profile's local data or persist credentials.
    profile = [web_port, api_port, prefix, *(env.get(key) for key in (
        'DATABASE_URL', 'MYSQL_HOST', 'MYSQL_PORT', 'MYSQL_DATABASE', 'MYSQL_USER', 'APP_ENV'))]
    key = hashlib.sha256(json.dumps(profile).encode()).hexdigest()[:20]
    directory = ROOT / 'tmp' / 'launcher'
    directory.mkdir(exist_ok=True, parents=True)
    ready = directory / (key + '.json')
    with (directory / (key + '.lock')).open('a+b') as handle:
        limit = time.monotonic() + 100
        waiting = False
        while not _lock(handle):
            if not waiting:
                print('正在连接已启动的工作台…', flush=True)
                waiting = True
            connected = False
            try:
                info = json.loads(ready.read_text('utf8'))
                w, a = port(info['web']), port(info['api'])
                if (args.web_port and w != web_port) or (args.api_port and a != api_port):
                    raise RuntimeError('已有工作台正在使用其他端口，请先关闭原工作台再指定端口。')
                web = f'http://{HOST}:{w}'
                api = f'http://{HOST}:{a}{prefix}'
                with LOCAL_HTTP.open(web, timeout=2) as page, LOCAL_HTTP.open(api+'/health', timeout=2) as health:
                    connected = ('智演安巷' in page.read(65536).decode('utf8')
                                 and json.load(health).get('status') == 'healthy')
            except (OSError, ValueError, KeyError, TypeError):
                pass
            if connected:
                print(f'已连接工作台  {web}    API  {api}', flush=True)
                if not args.smoke and not args.no_open:
                    open_workbench(web)
                yield None
                return
            if time.monotonic() >= limit:
                raise RuntimeError('另一个启动窗口仍未就绪，请检查其错误提示。')
            time.sleep(.4)
        ready.unlink(missing_ok=True)
        try:
            yield ready
        finally:
            ready.unlink(missing_ok=True)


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
            subprocess.run([require_tool('powershell.exe'), '-NoProfile', '-NonInteractive', '-File',
                            'scripts/qwen-local.ps1', '-Action', 'Start', '-Kind', name],
                           cwd=ROOT, check=True, timeout=45, creationflags=HIDDEN,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (subprocess.SubprocessError, OSError, RuntimeError):
            print(f'可选服务 {name} 未能启动。可查看 tmp/qwen-logs，工作台仍可使用。', flush=True)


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
                            cwd=FRONTEND, env={**os.environ, 'VITE_API_BASE_URL': api_url},
                            stdin=subprocess.PIPE, creationflags=HIDDEN)
    try:
        yield proc
    finally:
        if proc.stdin:
            proc.stdin.close()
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
    print('[1/4] 检查本机运行环境…', flush=True)
    node = require_tool('node')
    status = prepare()
    if status is not None:
        return status
    from dotenv import dotenv_values
    env = {**dotenv_values(ROOT / '.env'), **os.environ}
    web_port = args.web_port or port(env.get('FRONTEND_PORT') or 5173)
    api_port = args.api_port or port(env.get('BACKEND_PORT') or 8000)
    if args.web_port and args.api_port and web_port == api_port:
        raise RuntimeError('前端与后端需要分开使用端口。')
    os.chdir(BACKEND)
    sys.path.insert(0, str(BACKEND))
    from app.core.config import get_settings
    from pydantic import ValidationError
    try:
        settings = get_settings()
    except ValidationError as exc:
        fields = sorted({str(error['loc'][0]).upper() for error in exc.errors() if error['loc']})
        details = '，请核对 ' + '、'.join(fields) if fields else '，请参照 .env.example 检查配置'
        raise RuntimeError('无法读取项目 .env'+details+'。') from None
    if settings.app_env != 'development':
        raise RuntimeError('一键启动仅供本机开发和演示，正式部署请使用项目部署方式。')
    with workspace(env, web_port, api_port, settings.api_prefix, args) as ready:
        if ready is None:
            return 0
        api_port = choose_port(api_port, '后端', args.api_port, args.web_port)
        web_port = choose_port(web_port, '前端', args.web_port, api_port)
        return launch(args, node, web_port, api_port, ready)


def launch(args, node, web_port, api_port, ready):
    from app.core.config import get_settings
    web = f'http://{HOST}:{web_port}'
    settings = get_settings()
    if web not in settings.cors_origins.split(','):
        os.environ['CORS_ORIGINS'] = settings.cors_origins + ',' + web
        get_settings.cache_clear()
        settings = get_settings()
    api = f'http://{HOST}:{api_port}{settings.api_prefix}'
    print('[2/4] 连接数据库并启动服务…', flush=True)
    with backend(api_port) as worker:
        wait_for(api + '/health', worker.is_alive, check_db=True)
        print('[3/4] 加载工作台…', flush=True)
        with frontend(node, web_port, api) as vite:
            wait_for(web, lambda: vite.poll() is None)
            print(f'[4/4] 工作台已就绪  {web}    API  {api}', flush=True)
            if args.smoke:
                return 0
            ready.write_text(json.dumps({'web':web_port,'api':api_port}), encoding='utf8')
            if not args.no_open:
                open_workbench(web)
            if not args.no_models:
                Thread(target=local_models, args=(settings,), name='optional-models', daemon=True).start()
            print('按 Ctrl+C 退出工作台。千问独立服务可用 scripts/qwen-local.ps1 -Action Stop 关闭。', flush=True)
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
    except subprocess.CalledProcessError as exc:
        print(f'依赖安装失败（退出码 {exc.returncode}），请检查上方安装日志。', file=sys.stderr)
        raise SystemExit(1) from None
    except Exception as exc:
        print(f'启动失败，请检查运行环境和本地配置（{type(exc).__name__}）。', file=sys.stderr)
        raise SystemExit(1) from None
