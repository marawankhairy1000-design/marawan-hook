"""deobf by marawan — Railway backend (real engines)."""
import os, sys, subprocess, tempfile, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from flask import Flask, request, jsonify

app = Flask(__name__)
VENDOR = Path("/app/vendor")
TIMEOUT = 150

ENGINES = {
    "luraph":     {"dir": "luraph-v15",     "type": "python", "entry": "deob.py",
                   "args": lambda m, k: (["--static-only"] if m == "v1.1" else
                                        (["--engine", "deobf"] if m == "v1.2" else [])) +
                                       (["--key", k] if k else [])},
    "ironveil":   {"dir": "ironveil-v1",    "type": "node",   "entry": "deobfuscator/index.js",
                   "args": lambda m, k: []},
    "moonsec":    {"dir": "moonsec-deobf",  "type": "python", "entry": "deobfuscate.py",
                   "args": lambda m, k: []},
    "prometheus": {"dir": "unprom",         "type": "python", "entry": "unprom.py",
                   "args": lambda m, k: ["--devirt", "lift", "--rename", "all"] if m == "v1.3" else []},
    "ironbrew":   {"dir": "ironbrew-deobf", "type": "python", "entry": "deobfuscate.py",
                   "args": lambda m, k: []},
}

SIGS = {
    "luraph": ("LPH_ENCSTR", "LPH_CRASH", "Luraph"),
    "ironveil": ("Ironveil", "IRONVEIL"),
    "moonsec": ("MoonSec", "fxss_", "Federal#9999"),
    "prometheus": ("Prometheus", "pdeobf"),
    "ironbrew": ("IronBrew", "AztupBrew", "IB2", "--[[IB"),
}

def detect(code):
    for n, marks in SIGS.items():
        if any(m in code for m in marks):
            return n
    return None

def run_one(name, code, mode, key):
    cfg = ENGINES.get(name)
    if not cfg:
        return {"ok": False, "error": "unknown"}
    vdir = VENDOR / cfg["dir"]
    entry = vdir / cfg["entry"]
    if not entry.exists():
        return {"ok": False, "error": f"missing {cfg['dir']}"}
    with tempfile.TemporaryDirectory() as td:
        inp, out = Path(td) / "in.lua", Path(td) / "out.lua"
        inp.write_text(code, encoding="utf-8", errors="ignore")
        if cfg["type"] == "python":
            cmd = [sys.executable, "-u", str(entry), str(inp), "-o", str(out)] + cfg["args"](mode, key)
        else:
            cmd = ["node", str(entry), str(inp), str(out)] + cfg["args"](mode, key)
        try:
            subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT, cwd=str(vdir))
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"{name} timeout"}
        except Exception as e:
            return {"ok": False, "error": str(e)[:200]}
        if out.exists() and out.stat().st_size > 0:
            return {"ok": True, "code": out.read_text(encoding="utf-8", errors="ignore")}
        return {"ok": False, "error": f"{name} no output"}

def orchestrate(code, mode, key):
    start = time.time()
    det = detect(code)
    order = ([det] if det else []) + [n for n in ENGINES if n != det]
    attempts = []
    ex = ThreadPoolExecutor(max_workers=len(order))
    try:
        futs = {ex.submit(run_one, n, code, mode, key): n for n in order}
        for fut in as_completed(futs, timeout=165):
            n = futs[fut]
            try:
                res = fut.result()
            except Exception as e:
                res = {"ok": False, "error": str(e)[:200]}
            attempts.append({"tool": n, **res})
            if res.get("ok") and res.get("code"):
                return {"ok": True, "tool": n, "code": res["code"], "mode": mode,
                        "detected": det, "elapsed": round(time.time() - start, 2),
                        "attempts": attempts}
    except Exception:
        pass
    finally:
        ex.shutdown(wait=False, cancel_futures=True)
    return {"ok": False, "code": code, "mode": mode, "detected": det,
            "elapsed": round(time.time() - start, 2), "attempts": attempts,
            "message": "all engines failed"}

@app.route("/health")
def health():
    return jsonify({"ok": True,
                    "engines": {n: (VENDOR / c["dir"] / c["entry"]).exists()
                                for n, c in ENGINES.items()}})

@app.route("/deobfuscate", methods=["POST"])
def deobf():
    d = request.get_json(silent=True) or {}
    if not d.get("code"):
        return jsonify({"ok": False, "error": "code required"}), 400
    return jsonify(orchestrate(d["code"], d.get("mode", "v1.3"), d.get("key") or None))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
