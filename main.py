import os, re, time, json
from urllib.parse import urlparse
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from curl_cffi import requests

app = FastAPI()


@app.get("/")
def home():
    return {"status": "ok"}


@app.get("/get")
def get_final(url: str = Query(...)):
    try:
        s = requests.Session(impersonate="chrome120")

        # 1. Post page -> fastdl embed link
        html = s.get(url, timeout=30).text
        m1 = re.search(r'href="(https://fastdl\.beer/embed\.php\?download=[^"]+)"', html)
        if not m1:
            return JSONResponse({"error": "fastdl link not found"}, 404)

        # 2. Embed page -> reurl
        embed = s.get(m1.group(1), headers={"Referer": url}, timeout=30).text
        m2 = re.search(r'var reurl\s*=\s*"([^"]+)"', embed)
        if not m2:
            return JSONResponse({"error": "reurl not found"}, 404)

        m3 = re.search(r'link=(https://video-downloads\.googleusercontent\.com/[^"&\s]+)', m2.group(1))
        return {"final_url": m3.group(1) if m3 else m2.group(1)}
    except Exception as e:
        return JSONResponse({"error": str(e)}, 500)


# ---------------- BollyDrive ----------------
BD_POLL_GAP = 4
BD_MAX_POLLS = 15
BD_MAX_ENSURE = 12


def _bd_json(s, base, params, hdr):
    r = s.get(base + "/ajax.php", params=params, headers=hdr, timeout=30)
    t = r.text
    i, j = t.find("{"), t.rfind("}")
    if i == -1 or j == -1:
        return {"status": "error"}
    try:
        return json.loads(t[i:j + 1])
    except Exception:
        return {"status": "error"}


def _bd_r2(s, base, fid, hdr):
    d = _bd_json(s, base, {"ajax": "r2_direct", "op": "request", "id": fid, "source": "download"}, hdr)
    for _ in range(BD_MAX_POLLS):
        st = d.get("status")
        if st == "ready":
            return d.get("download_url") or f"{base}/embed/r2-download.php?id={fid}"
        if st in ("disabled", "blocked", "error"):
            return None
        time.sleep(BD_POLL_GAP)
        d = _bd_json(s, base, {"ajax": "r2_direct", "op": "status", "id": fid}, hdr)
    return None


def _bd_10g(s, base, fid, hdr):
    uploaded = False
    for _ in range(BD_MAX_ENSURE):
        d = _bd_json(s, base, {"ajax": "photos_dl", "op": "ensure", "id": fid}, hdr)
        st = d.get("status")

        if st == "ready":
            if d.get("download_url"):
                return d["download_url"]
            b64 = d.get("photos_url_b64")
            if b64:
                r = s.get(
                    base + "/process_download.php",
                    params={"data": b64, "id": fid},
                    headers=hdr, allow_redirects=False, timeout=30,
                )
                return r.headers.get("Location")
            return None

        if st == "need_upload":
            if uploaded:
                return None
            uploaded = True
            up = _bd_json(s, base, {"ajax": "ajaxU_submit", "ajaxSubmit": "photosup", "idd": fid}, hdr)
            if not (str(up.get("status")) == "1" and up.get("photos_url")):
                return None
            time.sleep(10)
            continue

        if st == "preparing":
            time.sleep(int(d.get("poll_interval_sec") or 8))
            continue

        return None
    return None


@app.get("/bollydrive")
def bollydrive(url: str = Query(...)):
    try:
        m = re.search(r"/file/(\d+)", url)
        if not m:
            return JSONResponse({"error": "invalid url"}, 400)
        fid = m.group(1)
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"

        s = requests.Session(impersonate="chrome120")
        hdr = {
            "X-Requested-With": "XMLHttpRequest",
            "Accept": "application/json",
            "Referer": url,
        }

        # cookies/session set karne ke liye page hit
        try:
            s.get(url, timeout=30)
        except Exception:
            pass

        # 1. R2 (sequential), 2. fail ho to 10Gbps
        final = _bd_r2(s, base, fid, hdr)
        if not final:
            final = _bd_10g(s, base, fid, hdr)

        if not final:
            return JSONResponse({"error": "final url not found"}, 404)
        return {"final_url": final}
    except Exception as e:
        return JSONResponse({"error": str(e)}, 500)


@app.get("/bollydrive_debug")
def bollydrive_debug(url: str = Query(...)):
    try:
        m = re.search(r"/file/(\d+)", url)
        if not m:
            return JSONResponse({"error": "invalid url"}, 400)
        fid = m.group(1)
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"

        s = requests.Session(impersonate="chrome120")
        hdr = {
            "X-Requested-With": "XMLHttpRequest",
            "Accept": "application/json",
            "Referer": url,
        }

        def raw(params):
            try:
                r = s.get(base + "/ajax.php", params=params, headers=hdr, timeout=30)
                return {"http": r.status_code, "body": r.text[:500]}
            except Exception as e:
                return {"exception": str(e)}

        out = {}

        try:
            pg = s.get(url, timeout=30)
            out["page"] = {"http": pg.status_code, "len": len(pg.text), "has_down_id": "down-id" in pg.text}
        except Exception as e:
            out["page"] = {"exception": str(e)}

        out["r2_request"] = raw({"ajax": "r2_direct", "op": "request", "id": fid, "source": "download"})
        time.sleep(4)
        out["r2_status"] = raw({"ajax": "r2_direct", "op": "status", "id": fid})
        out["10g_ensure"] = raw({"ajax": "photos_dl", "op": "ensure", "id": fid})

        return out
    except Exception as e:
        return JSONResponse({"error": str(e)}, 500)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
