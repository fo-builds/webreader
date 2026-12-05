import os, sys, traceback

os.environ['DEMO_FALLBACK'] = '1'
for p in ('/home/mainmirror/mysite', '/home/mainmirror/linknotes', '/home/mainmirror/linknotes/vendor'):
    if p not in sys.path:
        sys.path.insert(0, p)

from wsgi import application as mains_app

try:
    from app import app as links_app
except Exception:
    links_app = None
    try:
        with open('/home/mainmirror/linknotes_import_error.txt','w') as fh:
            fh.write(traceback.format_exc())
    except Exception:
        pass

# webreader (STEM2Connect demo): self-refresh from GitHub on boot, serve under /webreader
def _fetch(url):
    import urllib.request
    try:
        return urllib.request.urlopen(url, timeout=90).read()
    except Exception:
        proxy = urllib.request.ProxyHandler({'http': 'http://proxy.server:3128', 'https': 'http://proxy.server:3128'})
        return urllib.request.build_opener(proxy).open(url, timeout=90).read()

REPO = '/home/mainmirror/webreader'
if not os.access(os.path.dirname(REPO), os.W_OK):
    REPO = '/tmp/webreader'
wr_app = None
_repo_err = None
try:
    try:
        import io, shutil, tarfile, urllib.request
        os.makedirs(REPO, exist_ok=True)
        data = _fetch('https://github.com/fo-builds/webreader/archive/refs/heads/main.tar.gz')
        tmp = '/tmp/wr_extract'
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as tf:
            tf.extractall(tmp)
        root = os.path.join(tmp, os.listdir(tmp)[0])
        for f in os.listdir(root):
            if f.endswith('.py'):
                shutil.copy2(os.path.join(root, f), os.path.join(REPO, f))
    except Exception:
        _repo_err = traceback.format_exc()  # keep whatever is already in REPO
    if os.path.exists(os.path.join(REPO, 'wsgi.py')):
        sys.path.insert(0, REPO)
        saved = {}
        for name in ('reader', 'search', 'summarize', 'pdf'):
            if name in sys.modules:
                saved[name] = sys.modules.pop(name)
        import importlib.util
        spec = importlib.util.spec_from_file_location('webreader_wsgi', os.path.join(REPO, 'wsgi.py'))
        mod = importlib.util.module_from_spec(spec)
        sys.modules['webreader_wsgi'] = mod
        spec.loader.exec_module(mod)
        wr_app = mod.application
        for name in ('reader', 'search', 'summarize', 'pdf'):
            sys.modules.pop(name, None)
        sys.modules.update(saved)
        sys.modules.pop('webreader_wsgi', None)
        sys.path.remove(REPO)
except Exception:
    try:
        with open(REPO + '_import_error.txt', 'w') as fh:
            fh.write(traceback.format_exc() + '\n\nrefresh error:\n' + str(_repo_err))
    except Exception:
        pass


# optional local secrets (never stored in any repo)
try:
    import json as _json
    with open('/home/mainmirror/rf_secrets.json') as _sf:
        for _k, _v in _json.load(_sf).items():
            os.environ.setdefault(_k, str(_v))
except Exception:
    pass

# recallforge (Zyrelyx Global AI Hackathon demo): self-refresh from GitHub, serve under /recallforge
RF_REPO = '/home/mainmirror/recallforge'
if not os.access(os.path.dirname(RF_REPO), os.W_OK):
    RF_REPO = '/tmp/recallforge'
rf_app = None
_rf_err = None
try:
    try:
        import io, shutil, tarfile, urllib.request
        os.makedirs(RF_REPO, exist_ok=True)
        data = _fetch('https://github.com/fo-builds/recallforge/archive/refs/heads/main.tar.gz')
        tmp = '/tmp/rf_extract'
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as tf:
            tf.extractall(tmp)
        root = os.path.join(tmp, os.listdir(tmp)[0])
        shutil.rmtree(RF_REPO, ignore_errors=True)
        shutil.copytree(root, RF_REPO)
    except Exception:
        _rf_err = traceback.format_exc()  # keep whatever is already in RF_REPO
    if os.path.exists(os.path.join(RF_REPO, 'recallforge', 'web', 'webapp.py')):
        sys.path.insert(0, RF_REPO)
        os.environ['APP_ROOT_URL_PREFIX'] = '/recallforge'
        import importlib
        import recallforge.web.webapp as _rfmod
        rf_app = _rfmod.app
        sys.path.remove(RF_REPO)
        # leave the package importable for session warm state
except Exception:
    try:
        with open(RF_REPO + '_import_error.txt', 'w') as fh:
            fh.write(traceback.format_exc() + '\n\nrefresh error:\n' + str(_rf_err))
    except Exception:
        pass

RF_PREFIX = '/recallforge'

WR_PREFIX = '/webreader'
PREFIX = '/linknotes'

def application(environ, start_response):
    path = environ.get('PATH_INFO', '')
    if rf_app is not None and (path == RF_PREFIX or path.startswith(RF_PREFIX + '/')):
        environ['SCRIPT_NAME'] = RF_PREFIX
        environ['PATH_INFO'] = path[len(RF_PREFIX):] or '/'
        return rf_app(environ, start_response)
    if wr_app is not None and (path == WR_PREFIX or path.startswith(WR_PREFIX + '/')):
        environ['SCRIPT_NAME'] = WR_PREFIX
        environ['PATH_INFO'] = path[len(WR_PREFIX):] or '/'
        return wr_app(environ, start_response)
    if links_app is not None and (path == PREFIX or path.startswith(PREFIX + '/')):
        environ['SCRIPT_NAME'] = PREFIX
        environ['PATH_INFO'] = path[len(PREFIX):] or '/'
        return links_app(environ, start_response)
    return mains_app(environ, start_response)
