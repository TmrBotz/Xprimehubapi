import os
import re
import time
import random
from curl_cffi import requests

API_KEY = os.environ.get("146beb6f36f6f625715fdd89622fe727")
CACHE_TTL = 600  # 10 minute
_cache = {}  # url -> (time, final_url)


def _scraperapi(url: str, render: bool = False):
    params = {"api_key": API_KEY, "url": url}
    if render:
        params["render"] = "true"
    r = requests.get("https://api.scraperapi.com/", params=params, timeout=70)
    return r.status_code, r.text


def fetch_html(url: str) -> str:
    # Key nahi hai to purana curl_cffi
    if not API_KEY:
        s = requests.Session(impersonate="chrome120")
        return s.get(url, timeout=30).text

    # Pehle bina render (kam credits), na mile to render=true se retry
    html = ""
    for render in (False, True):
        _, html = _scraperapi(url, render)
        if "class='container'" in html:
            return html
    return html


def get_final(url: str):
    hit = _cache.get(url)
    if hit and time.time() - hit[0] < CACHE_TTL:
        return hit[1]

    page = fetch_html(url)

    cloud = None
    add_token = False
    direct = None
    for href, cls in re.findall(r"<a\s+href='([^']+)'\s+class='([^']*)'", page):
        classes = cls.split()
        if "download-link" in classes and not cloud:
            cloud = href
            add_token = True
        elif "button2" in classes and "t.me" not in href and not cloud:
            cloud = href  # /drive/ page ka Fast Cloud (JS token nahi)
        elif "button" in classes and not direct:
            direct = href

    final = None
    # 1. Cloud (download-link par page ka JS jaisa random token jodna)
    if cloud:
        if add_token:
            token = random.randint(1000000000, 9999999999)
            sep = "&" if "?" in cloud else "?"
            final = f"{cloud}{sep}token={token}"
        else:
            final = cloud
    # 2. Direct Download (token pehle se hota hai)
    elif direct:
        final = direct

    if final:
        _cache[url] = (time.time(), final)
    return final


def debug_page(url: str):
    if API_KEY:
        status, html = _scraperapi(url)
        return {"via": "scraperapi", "status": status, "length": len(html), "html_start": html[:500]}
    s = requests.Session(impersonate="chrome120")
    r = s.get(url, timeout=30)
    return {
        "via": "curl_cffi",
        "final_page_url": str(r.url),
        "status": r.status_code,
        "length": len(r.text),
        "html_start": r.text[:500],
    }
