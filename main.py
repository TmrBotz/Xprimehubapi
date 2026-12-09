import os, re
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from curl_cffi import requests
from filesdl import get_final as filesdl_get_final, debug_page as filesdl_debug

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


@app.get("/filesdl")
def filesdl_route(url: str = Query(...), debug: int = 0):
    try:
        if debug:
            return filesdl_debug(url)
        final = filesdl_get_final(url)
        if not final:
            return JSONResponse({"error": "download link not found"}, 404)
        return {"final_url": final}
    except Exception as e:
        return JSONResponse({"error": str(e)}, 500)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
