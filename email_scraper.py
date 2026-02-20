import csv
import os
import re
import time
from collections import deque
from pathlib import Path
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from retreiving import get_html

# ============ CRAWLER SETTINGS ============
MAX_PAGES = 50  # Maximum pages to crawl per website
DELAY_SECONDS = 1  # Delay between requests (be nice to servers, but faster)
SKIP_EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.zip', '.mp4', '.mp3', '.css', '.js'}

# ============ PROXY (OPTIONAL) ============
# Use WITHOUT proxy (default): leave USE_PROXY = False. Run: python email_scraper.py https://example.com
# Use WITH proxy: set USE_PROXY = True and set PROXY_URL to your proxy (e.g. from a residential provider).
# You can also pass proxy via -p on command line or HTTP_PROXY env var (no need to change this file).
USE_PROXY = False
PROXY_URL = ""  # e.g. "http://user:pass@proxy.example.com:8080" — only used when USE_PROXY is True
# ==========================================


def extract_page_title(html: str) -> str:
    """Extract the page title from HTML (the <title> tag)."""
    soup = BeautifulSoup(html, 'html.parser')
    title_tag = soup.find('title')
    if title_tag:
        return title_tag.get_text(strip=True)
    return "Unknown"


def get_domain(url: str) -> str:
    """Get the netloc (domain) from a URL for same-domain filtering."""
    parsed = urlparse(url)
    return parsed.netloc or ""


def normalize_url(url: str, base: str) -> str:
    """Convert relative URL to absolute and remove fragment."""
    full = urljoin(base, url)
    parsed = urlparse(full)
    # Remove fragment and query for deduplication
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip('/') or f"{parsed.scheme}://{parsed.netloc}/"


def extract_links(html: str, base_url: str, same_domain: str) -> set[str]:
    """Extract same-domain links from HTML."""
    soup = BeautifulSoup(html, 'html.parser')
    links = set()
    for a in soup.find_all('a', href=True):
        href = a['href'].strip()
        if href.startswith('#') or href.startswith('mailto:') or href.startswith('tel:'):
            continue
        full = normalize_url(href, base_url)
        if get_domain(full) != same_domain:
            continue
        if any(full.lower().endswith(ext) for ext in SKIP_EXTENSIONS):
            continue
        links.add(full)
    return links


def extract_emails(html: str) -> set[str]:
    """
    Extract all email addresses from HTML content.
    Returns a set of unique email addresses.
    """
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    emails = re.findall(email_pattern, html, re.IGNORECASE)

    soup = BeautifulSoup(html, 'html.parser')
    mailto_links = soup.find_all('a', href=re.compile(r'^mailto:'))
    for link in mailto_links:
        email = link.get('href', '').replace('mailto:', '').split('?')[0]
        if email and '@' in email:
            emails.append(email.strip())

    unique_emails = set()
    false_positives = {'example.com', 'test@test.com', 'email@example.com'}
    image_extensions = {'.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.bmp', '.ico'}

    for email in emails:
        email_lower = email.lower().strip()
        if email_lower in false_positives:
            continue
        if any(email_lower.endswith(ext) for ext in image_extensions):
            continue
        if re.search(r'@\d+x', email_lower) or re.search(r'\d+x\d+', email_lower):
            continue
        parts = email_lower.split('@')
        if len(parts) == 2:
            domain = parts[1]
            if domain and domain[0].isdigit():
                continue
            if re.match(r'^[\d.]+$', domain.split('.')[0]):
                continue
        if re.match(r'^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}$', email_lower):
            domain_part = email_lower.split('@')[1].split('.')[-1]
            if len(domain_part) >= 2 and not domain_part.isdigit():
                unique_emails.add(email_lower)
    return unique_emails


# ---------- Proxy helpers (only used when proxy is enabled) ----------
def _get_proxy_for_request(proxy_list: list[str] | None, request_index: int) -> str | None:
    """Return proxy for this request. Rotates through list if multiple proxies given. None = no proxy."""
    if not proxy_list:
        return None
    return proxy_list[request_index % len(proxy_list)]


def scrape_emails_from_url(
    url: str,
    output_file: str = None,
    max_pages: int = MAX_PAGES,
    crawl_site: bool = True,
    proxies: list[str] | None = None,
) -> set[str]:
    """
    Scrape emails from a URL. If crawl_site is True, follows links on the same domain.

    Args:
        url: Starting URL to scrape.
        output_file: Optional CSV output path.
        max_pages: Max pages to crawl.
        crawl_site: Whether to follow same-domain links.
        proxies: Optional list of proxy URLs. Rotates through them per request.
                 e.g. ['http://user:pass@proxy1:port', 'http://proxy2:port']
    """
    if not url.startswith(('http://', 'https://')):
        url = 'https://' + url

    base_domain = get_domain(url)
    to_visit = deque([url])
    visited = set()
    all_emails: list[tuple[str, str]] = []  # (email, page_title)
    request_count = 0

    for page_num in range(max_pages):
        if not to_visit:
            break

        current_url = to_visit.popleft()
        if current_url in visited:
            continue
        visited.add(current_url)

        # Proxy: use only if proxies list is set (from config, CLI -p, or env). Otherwise no proxy.
        proxy = _get_proxy_for_request(proxies, request_count) if proxies else None
        if proxy:
            print(f"[{page_num + 1}/{max_pages}] Fetching (via proxy): {current_url}")
        else:
            print(f"[{page_num + 1}/{max_pages}] Fetching: {current_url}")

        try:
            html = get_html(current_url, proxy=proxy)
            request_count += 1
        except Exception as e:
            print(f"  Skipped (error): {e}")
            continue

        page_title = extract_page_title(html)
        emails = extract_emails(html)
        for email in emails:
            all_emails.append((email, page_title))

        if emails:
            print(f"  Found {len(emails)} email(s): {', '.join(sorted(emails))}")

        if crawl_site:
            links = extract_links(html, current_url, base_domain)
            for link in links:
                if link not in visited:
                    to_visit.append(link)

        time.sleep(DELAY_SECONDS)

    if not all_emails:
        print("No email addresses found.")
        return set()

    unique_emails = {e[0] for e in all_emails}
    print(f"\nTotal: {len(unique_emails)} unique email(s) from {len(visited)} page(s)")

    # Save to CSV
    script_dir = Path(__file__).resolve().parent
    output_path = Path(output_file).resolve() if output_file else script_dir / "emails.csv"
    print(f"Saving to: {output_path}")

    existing_rows = []
    if output_path.exists():
        try:
            with open(output_path, 'r', encoding='utf-8', newline='') as f:
                reader = csv.reader(f)
                existing_rows = list(reader)
        except Exception as e:
            print(f"Warning: Could not read existing file: {e}")

    existing_pairs = set()
    valid_existing_rows = []
    for row in existing_rows[1:] if len(existing_rows) > 1 else []:
        if len(row) >= 2 and '@' in str(row[0]):
            existing_pairs.add((str(row[0]).lower().strip(), str(row[1]).strip()))
            valid_existing_rows.append(row)

    seen_this_run = set()
    new_rows = []
    for email, page_title in all_emails:
        pair = (email, page_title)
        if pair not in existing_pairs and pair not in seen_this_run:
            new_rows.append([email, page_title])
            existing_pairs.add(pair)
            seen_this_run.add(pair)

    with open(output_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['email', 'website'])
        writer.writerows(valid_existing_rows)
        writer.writerows(new_rows)

    if new_rows:
        print(f"Added {len(new_rows)} new row(s). Saved to: {output_path}")
    else:
        print(f"No new emails (all already in file). Saved to: {output_path}")

    return unique_emails


if __name__ == "__main__":
    import sys

    args = sys.argv[1:]
    proxies = None
    positional = []

    i = 0
    while i < len(args):
        if args[i] in ("-p", "--proxy"):
            if i + 1 < len(args):
                proxies = [p.strip() for p in args[i + 1].split(",") if p.strip()]
                i += 2
                continue
        elif args[i] in ("-f", "--proxy-file"):
            if i + 1 < len(args):
                path = Path(args[i + 1])
                if path.exists():
                    proxies = [ln.strip() for ln in path.read_text().splitlines() if ln.strip()]
                i += 2
                continue
        else:
            positional.append(args[i])
        i += 1

    url = positional[0] if positional else None
    output_file = None
    max_pages = MAX_PAGES
    if len(positional) > 1:
        if positional[-1].isdigit():
            max_pages = int(positional[-1])
            output_file = positional[1] if len(positional) > 2 else None
        else:
            output_file = positional[1]

    if not url:
        url = input("Enter the URL to scrape: ").strip()
    if not url:
        print("Error: No URL provided")
        sys.exit(1)

    # ---------- Proxy: optional ----------
    # Priority: 1) -p / -f on command line  2) PROXY or HTTP_PROXY env  3) USE_PROXY + PROXY_URL in config above
    if not proxies and os.environ.get("PROXY"):
        proxies = [os.environ["PROXY"]]
    if not proxies and os.environ.get("HTTP_PROXY"):
        proxies = [os.environ["HTTP_PROXY"]]
    if not proxies and USE_PROXY and PROXY_URL:
        proxies = [PROXY_URL]

    try:
        scrape_emails_from_url(url, output_file, max_pages=max_pages, proxies=proxies)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)
