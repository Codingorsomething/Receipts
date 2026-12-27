import json, math, os, re, socket, time, urllib.request
from collections import Counter
import fitz, psutil

MODEL = os.getenv("MODEL", "granite3.3:2b")          # 2.5B params, Apache-2.0
CHUNK = int(os.getenv("CHUNK", "300"))               # words per passage
REFUSE = "NOT IN DOCUMENT"

# Air gap: this process may only open connections to itself
_connect = socket.socket.connect
def _local_only(sock, addr):
    if isinstance(addr, tuple) and addr[0] not in ("127.0.0.1", "::1", "localhost"):
        raise ConnectionError(f"Blocked outbound connection to {addr[0]}")
    return _connect(sock, addr)
socket.socket.connect = _local_only
http = urllib.request.build_opener(urllib.request.ProxyHandler({}))

STOP = set("a an the of in on for to is are was what which how many much does do and or by with be as at this that".split())
def words(t): return re.findall(r"[a-z0-9]+", t.lower())
def terms(t): return [w for w in words(t) if w not in STOP]

class Index:
    """BM25 over overlapping passages, each tied to one PDF page."""
    def __init__(self, path):
        self.path, self.chunks = path, []
        doc = fitz.open(path)
        self.pages = len(doc)
        for n, page in enumerate(doc, 1):
            w = page.get_text().split()
            for i in range(0, len(w), CHUNK * 2 // 3):
                self.chunks.append((n, " ".join(w[i:i + CHUNK])))
                if i + CHUNK >= len(w): break
        if not self.chunks: raise ValueError("No text found. Use a text PDF, not a scan.")
        self.tf = [Counter(terms(c)) for _, c in self.chunks]
        self.df = Counter(t for tf in self.tf for t in tf)
        self.avg = sum(sum(t.values()) for t in self.tf) / len(self.tf)

    def search(self, q, k=4):
        N = len(self.chunks)
        def score(tf):
            L = sum(tf.values())
            return sum(math.log(1 + (N - self.df[t] + .5) / (self.df[t] + .5)) *
                       tf[t] * 2.5 / (tf[t] + 1.5 * (.25 + .75 * L / self.avg))
                       for t in set(terms(q)) if t in tf)
        best = sorted(range(N), key=lambda i: score(self.tf[i]), reverse=True)[:k]
        return [self.chunks[i] for i in best]

def generate(q, hits):
    ctx = "\n\n".join(f"[page {p}] {c}" for p, c in hits)
    prompt = (f"Answer using only the passages. Reply as JSON with keys answer, quote, page. "
              f"quote is copied word for word from one passage and proves the answer. "
              f'If the passages do not contain the answer, set answer to "{REFUSE}".\n\n{ctx}\n\nQuestion: {q}')
    body = {"model": MODEL, "prompt": prompt, "stream": False, "format": "json",
            "options": {"temperature": 0, "seed": 7, "num_ctx": 4096, "num_predict": 300}}
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate",
                                 json.dumps(body).encode(), {"Content-Type": "application/json"})
    raw = json.load(http.open(req, timeout=600))["response"]
    try: out = json.loads(raw)
    except ValueError: out = {"answer": raw}
    if not isinstance(out, dict): out = {"answer": str(out)}
    return {k: str(out.get(k) or "") for k in ("answer", "quote", "page")}

def gate(q, out, hits):
    """Trust nothing the model says until the document backs it. Returns (ok, page, reason)."""
    ans, quote = out["answer"], words(out["quote"])
    if not ans or REFUSE.lower() in ans.lower(): return False, None, "Model found no answer"
    if len(quote) < 3: return False, None, "No usable quote"
    best, page, text = 0, None, ""
    for p, c in hits:
        w = words(c)
        for i in range(max(1, len(w) - len(quote) + 1)):
            overlap = sum((Counter(quote) & Counter(w[i:i + len(quote)])).values()) / len(quote)
            if overlap > best: best, page, text = overlap, p, c
    if best < .8: return False, None, f"Quote is not in the document ({best:.0%} match)"
    missing = set(re.findall(r"\d+", ans)) - set(re.findall(r"\d+", out["quote"] + " " + q))
    if missing: return False, page, f"Number {', '.join(missing)} is not in the quoted text"
    a, known = set(terms(ans)), set(terms(text + " " + q))
    if a and len(a & known) / len(a) < .6: return False, page, "Answer uses words the source does not"
    return True, page, f"Quote verified on page {page}"

def memory_mb():
    total = 0
    for p in psutil.process_iter(["name", "memory_info"]):
        if "ollama" in (p.info["name"] or "").lower() or "llama" in (p.info["name"] or "").lower():
            if p.info["memory_info"]: total += p.info["memory_info"].rss
    return round((total + psutil.Process().memory_info().rss) / 1e6)

def ask(index, q):
    t = time.time()
    hits = index.search(q)
    out = generate(q, hits)
    ok, page, reason = gate(q, out, hits)
    return {**out, "ok": ok, "page_used": page, "reason": reason, "hits": hits,
            "seconds": round(time.time() - t, 2), "final": out["answer"] if ok else REFUSE}

def receipt(index, page, quote):
    """Render the source page with the proof highlighted."""
    pg = fitz.open(index.path)[page - 1]
    w = quote.split()
    for i in range(0, len(w), 5):
        for r in pg.search_for(" ".join(w[i:i + 5])): pg.add_highlight_annot(r)
    return pg.get_pixmap(dpi=110).tobytes("png")
