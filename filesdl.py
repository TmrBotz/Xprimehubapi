import re
import random
from curl_cffi import requests


def get_final(url: str):
    s = requests.Session(impersonate="chrome120")
    # redirect (new1.filesdl.in -> new6.filesdl.top etc.) auto follow hota hai
    page = s.get(url, timeout=30).text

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

    # 1. Cloud (download-link par page ka JS jaisa random token jodna)
    if cloud:
        if not add_token:
            return cloud
        token = random.randint(1000000000, 9999999999)
        sep = "&" if "?" in cloud else "?"
        return f"{cloud}{sep}token={token}"

    # 2. Direct Download (token pehle se hota hai)
    if direct:
        return direct

    return None


def debug_page(url: str):
    s = requests.Session(impersonate="chrome120")
    r = s.get(url, timeout=30)
    return {
        "final_page_url": str(r.url),
        "status": r.status_code,
        "length": len(r.text),
        "html_start": r.text[:500],
    }
