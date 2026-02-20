import os
import requests


def get_html(url: str, proxy: str | None = None) -> str:
    """
    Make an HTTP GET request and return the HTML content as a string.
    Raises for non-2xx responses.

    Works with or without proxy:
    - proxy=None and no env vars → direct connection (no proxy).
    - proxy="http://user:pass@host:port" → use that proxy.
    - proxy=None but HTTP_PROXY/HTTPS_PROXY set → use env proxy.
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; ARM Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    # ---------- PROXY (optional): set proxies only if you want to use a proxy ----------
    proxies = None
    if proxy:
        proxies = {"http": proxy, "https": proxy}
    else:
        http_p = os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy")
        https_p = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or http_p
        if http_p or https_p:
            proxies = {"http": http_p or https_p, "https": https_p or http_p}
    # When proxies is None, requests uses direct connection (no proxy).
    # ----------

    resp = requests.get(url, headers=headers, proxies=proxies, timeout=15)
    resp.raise_for_status()
    return resp.text


if __name__ == "__main__":
    print(get_html("https://pypi.org/project/beautifulsoup4/")[:500])
