"""WSGI entry point for hosts that run WSGI (PythonAnywhere etc). Same endpoints as server.py."""
import json, os, tempfile
from urllib.parse import urlparse, parse_qs

from reader import fetch
from search import search as web_search
from summarize import summarize
try:
    from pdf import make_pdf
except Exception:
    make_pdf = None

def _json(body, code=200):
    b = json.dumps(body, ensure_ascii=False).encode()
    return code, [("Content-Type", "application/json; charset=utf-8"), ("Content-Length", str(len(b)))], b

def application(environ, start_response):
    u = urlparse(environ.get("PATH_INFO", "/"))
    q = parse_qs(environ.get("QUERY_STRING", ""))
    try:
        if u.path == "/read":
            r = fetch(q["url"][0])
            c, h, b = _json({"title": r["title"], "text": r["text"], "links": r["links"][:80], "url": r["url"]})
        elif u.path == "/search":
            c, h, b = _json({"query": q["q"][0], "results": web_search(q["q"][0], int(q.get("n", ["8"])[0]))})
        elif u.path == "/summarize":
            r = fetch(q["url"][0]); text = r["text"] or ""
            if not text:
                c, h, b = _json({"error": "no readable text on that page", "title": r["title"], "url": r["url"]}, 422)
            else:
                c, h, b = _json({"title": r["title"], "bullets": summarize(text, n=int(q.get("n", ["5"])[0])), "url": r["url"]})
        elif u.path == "/pdf":
            r = fetch(q["url"][0]); text = r["text"] or ""
            if not text:
                c, h, b = _json({"error": "no readable text on that page"}, 422)
            else:
                fd, path = tempfile.mkstemp(suffix=".pdf"); os.close(fd)
                if make_pdf is None:
                    raise RuntimeError("pdf rendering unavailable on this host")
                make_pdf(r["title"], text, path)
                data = open(path, "rb").read(); os.unlink(path)
                c = 200; h = [("Content-Type", "application/pdf"), ("Content-Disposition", 'attachment; filename="webreader.pdf"'), ("Content-Length", str(len(data)))]
                b = data
        elif u.path == "/health":
            c, h, b = _json({"ok": True, "service": "webreader"})
        else:
            c, h, b = _json({"error": "unknown endpoint", "endpoints": ["/read?url=", "/search?q=", "/summarize?url=&n=", "/pdf?url="]}, 404)
    except KeyError:
        c, h, b = _json({"error": "missing url= or q= parameter"}, 400)
    except Exception as e:
        c, h, b = _json({"error": str(e)}, 502)
    start_response(f"{c} OK" if c == 200 else f"{c} Error", h)
    return [b]
