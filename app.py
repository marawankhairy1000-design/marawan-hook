"""deobf by marawan v3.0 — Vercel gateway."""
import re, time, base64, json, os, hashlib, requests
from collections import OrderedDict
from threading import Lock
from flask import Flask, request, jsonify, Response

app = Flask(__name__)
BACKEND = os.environ.get("RAILWAY_URL", "").rstrip("/")
CACHE_MAX = 100
_cache, _lock = OrderedDict(), Lock()

def _cache_get(k):
    with _lock:
        if k in _cache:
            _cache.move_to_end(k)
            return _cache[k]
    return None

def _cache_set(k, v):
    with _lock:
        _cache[k] = v
        _cache.move_to_end(k)
        while len(_cache) > CACHE_MAX:
            _cache.popitem(last=False)

def self_heuristic(code, mode):
    out, changes = code, []
    rounds = {"v1.1": 1, "v1.2": 3, "v1.3": 6}.get(mode, 6)
    for _ in range(rounds):
        prev = out
        out = re.sub(r"\\(\d{1,3})", lambda m: chr(int(m.group(1))) if int(m.group(1)) < 256 else m.group(0), out)
        out = re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), out)
        def _char(m):
            nums = [int(x) for x in m.group(1).split(",") if x.strip().isdigit()]
            if len(nums) >= 2:
                s = "".join(chr(n) for n in nums if 0 <= n <= 0x10FFFF)
                if all(c.isprintable() or c in "\n\r\t" for c in s):
                    return json.dumps(s)
            return m.group(0)
        out = re.sub(r"string\.char\s*\(([^)]+)\)", _char, out)
        def _b64(m):
            raw = m.group(1)
            for pad in ["", "=", "=="]:
                try:
                    dec = base64.b64decode(raw + pad).decode("utf-8", "ignore")
                    if len(dec) > 10 and any(k in dec for k in ("local", "function", "print", "return")):
                        return f"loadstring({json.dumps(dec)})"
                except Exception:
                    pass
            return m.group(0)
        out = re.sub(r'load(?:string)?\s*\(\s*["\']([A-Za-z0-9+/=_-]{20,})["\']\s*\)', _b64, out)
        def _join(m):
            parts = re.findall(r'"([^"]*)"|\'([^\']*)\'', m.group(0))
            return json.dumps("".join(a or b for a, b in parts))
        out = re.sub(r'(?:["\'][^"\']*["\']\s*\.\.\s*)+["\'][^"\']*["\']', _join, out)
        if out == prev:
            break
    if out != code:
        changes.append("self_heuristic")
    return out, changes

@app.route("/")
def index():
    return Response(HTML, mimetype="text/html")

@app.route("/api/health")
def health():
    ok = False
    if BACKEND:
        try:
            ok = requests.get(f"{BACKEND}/health", timeout=3).ok
        except Exception:
            pass
    return jsonify({"ok": True, "version": "3.0", "backend_connected": ok})

@app.route("/api/deobfuscate", methods=["POST"])
def api_deob():
    d = request.get_json(silent=True) or {}
    code = d.get("code", "")
    mode = d.get("mode", "v1.3")
    key = d.get("key") or None
    if not isinstance(code, str) or not code.strip():
        return jsonify({"ok": False, "error": "أرسل حقل code كنص"}), 400
    if len(code) > 2 * 1024 * 1024:
        return jsonify({"ok": False, "error": "الكود أكبر من 2MB"}), 413
    ck = hashlib.sha256((code + mode + (key or "")).encode()).hexdigest()
    cached = _cache_get(ck)
    if cached:
        cached["cached"] = True
        return jsonify(cached)
    if BACKEND:
        try:
            r = requests.post(f"{BACKEND}/deobfuscate", json={"code": code, "mode": mode, "key": key}, timeout=160)
            if r.ok:
                result = r.json()
                result["version"] = "deobf by marawan v3.0"
                _cache_set(ck, result)
                return jsonify(result)
        except Exception:
            pass
    hcode, changes = self_heuristic(code, mode)
    result = {
        "ok": hcode != code,
        "tool": "self-heuristic (backend unavailable)" if BACKEND else "self-heuristic",
        "code": hcode if hcode != code else code,
        "mode": mode, "changes": changes,
        "note": "النتيجة من المحرك الذاتي فقط.",
    }
    _cache_set(ck, result)
    return jsonify(result)

HTML = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>deobf by marawan v3.0</title>
<style>
:root{--bg:#0b1220;--card:#111a2e;--line:#1e2b45;--txt:#e6edf7;--mut:#8fa3c0;--acc:#4f8cff;--ok:#4ade80;--bad:#f87171}
*{box-sizing:border-box}
body{margin:0;font-family:system-ui,Tahoma,sans-serif;background:var(--bg);color:var(--txt);padding:20px;max-width:1400px;margin:0 auto}
h1{font-size:22px;margin:0 0 4px;display:flex;align-items:center;gap:10px}
.badge{background:var(--acc);color:#fff;border-radius:6px;padding:2px 8px;font-size:12px;font-weight:normal}
.sub{color:var(--mut);font-size:13px;margin-bottom:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px}
label{display:block;font-size:13px;color:var(--mut);margin-bottom:6px}
textarea{width:100%;height:280px;background:#0a1020;color:var(--txt);border:1px solid var(--line);border-radius:8px;padding:10px;font-family:monospace;font-size:12.5px;direction:ltr;text-align:left;resize:vertical}
.row{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0;align-items:center}
button{background:var(--acc);color:#fff;border:0;border-radius:8px;padding:10px 18px;font-size:14px;cursor:pointer}
button:disabled{opacity:.5;cursor:default}
button.ghost{background:transparent;border:1px solid var(--line);color:var(--mut)}
select,input{background:#0a1020;color:var(--txt);border:1px solid var(--line);border-radius:8px;padding:8px 10px;font-size:13px}
pre{background:#0a1020;border:1px solid var(--line);border-radius:8px;padding:10px;overflow:auto;max-height:320px;direction:ltr;text-align:left;font-size:12px;white-space:pre-wrap;word-break:break-word;margin:0;font-family:monospace}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:14px}
@media(max-width:900px){.grid{grid-template-columns:1fr}}
.meta{font-size:12px;color:var(--mut);margin-top:8px;line-height:1.8}
.pill{display:inline-block;background:#16233d;border:1px solid var(--line);border-radius:999px;padding:3px 10px;font-size:12px;margin:2px}
.ok{color:var(--ok)}.bad{color:var(--bad)}
</style></head>
<body>
<h1>deobf by marawan <span class="badge">v3.0</span></h1>
<div class="sub">Luraph · IronVeil · MoonSec · Prometheus · IronBrew · self-heuristic</div>
<div class="card">
  <label>الكود المشفر</label>
  <textarea id="input" placeholder="الصق السكربت هنا..."></textarea>
  <div class="row">
    <select id="mode">
      <option value="v1.1">v1.1 — سريع</option>
      <option value="v1.2">v1.2 — متوسط</option>
      <option value="v1.3" selected>v1.3 — كامل</option>
    </select>
    <input id="key" placeholder="Luraph key" style="width:170px">
    <button id="run">🔓 فك التشفير</button>
    <button id="clear" class="ghost">مسح</button>
    <span id="status" style="color:var(--mut);font-size:13px"></span>
  </div>
</div>
<div class="grid">
  <div class="card">
    <div style="display:flex;justify-content:space-between;margin-bottom:6px">
      <label style="margin:0">النتيجة</label>
      <button id="copy" class="ghost" style="padding:4px 10px;font-size:12px">📋 نسخ</button>
    </div>
    <pre id="output">// النتيجة هتظهر هنا</pre>
  </div>
  <div class="card">
    <label>التقرير</label>
    <div id="report" class="meta">لسه مفيش محاولة.</div>
  </div>
</div>
<script>
const $=id=>document.getElementById(id);
$("clear").onclick=()=>{$("input").value="";$("output").textContent="//";$("report").innerHTML="";$("status").textContent="";};
$("copy").onclick=()=>{navigator.clipboard.writeText($("output").textContent);$("copy").textContent="✅";setTimeout(()=>$("copy").textContent="📋 نسخ",1200);};
$("run").onclick=async()=>{
  const code=$("input").value.trim();if(!code)return alert("الصق الكود");
  $("run").disabled=true;$("run").textContent="جاري...";
  $("output").textContent="// انتظر...";$("report").innerHTML="";$("status").textContent="⏳";
  const t0=Date.now();
  try{
    const res=await fetch("/api/deobfuscate",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({code,mode:$("mode").value,key:$("key").value||undefined})});
    const d=await res.json();
    $("output").textContent=d.code||"//";
    let h=`<div>الحالة: <b class="${d.ok?'ok':'bad'}">${d.ok?'✅':'❌'}</b>${d.cached?' (cached)':''}</div>`;
    h+=`<div>الأداة: <b>${d.tool||'—'}</b></div>`;
    if(d.changes&&d.changes.length)h+=`<div>${d.changes.map(c=>`<span class="pill">${c}</span>`).join("")}</div>`;
    if(d.note)h+=`<div style="color:#fbbf24">${d.note}</div>`;
    $("report").innerHTML=h;
    $("status").textContent=`✅ ${((Date.now()-t0)/1000).toFixed(1)}s`;
  }catch(e){$("output").textContent="// "+e.message;$("status").textContent="❌";}
  finally{$("run").disabled=false;$("run").textContent="🔓 فك التشفير";}
};
</script></body></html>"""

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
