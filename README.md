# Email Scraper

A Python tool that crawls websites and extracts email addresses. Saves results to CSV with the page/site name.

## Setup

1. Clone the repo and go to the project folder:
   ```bash
   cd scrapper
   ```

2. Create a virtual environment:
   ```bash
   python3 -m venv venv
   source venv/bin/activate   # On Windows: venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## With or without proxy

The scraper works **both ways**:

- **Without proxy (default)** — Use it as-is. No proxy config needed.
- **With proxy** — Optional. Use the config in the code, or `-p` / env vars (see below).

In `email_scraper.py` you’ll see a clear **PROXY (OPTIONAL)** section at the top. To use a proxy from the config, set `USE_PROXY = True` and set `PROXY_URL` to your proxy address. Leave `USE_PROXY = False` to run without proxy.

## Usage

```bash
# Without proxy (default) — crawl and save to emails.csv
python email_scraper.py https://example.com

# Custom output file
python email_scraper.py https://example.com my_emails.csv

# Limit to 10 pages
python email_scraper.py https://example.com emails.csv 10

# ---------- With proxy (optional) ----------
# Command line
python email_scraper.py https://example.com -p http://user:pass@proxy.example.com:8080

# Rotate through multiple proxies
python email_scraper.py https://example.com -p "http://proxy1:port,http://proxy2:port"

# Proxies from file (one per line)
python email_scraper.py https://example.com -f proxies.txt

# Environment variable
export HTTP_PROXY=http://user:pass@proxy:8080
python email_scraper.py https://example.com
```

## Proxies (optional)

When crawling many pages, some sites may flag requests. Using a **residential proxy** is optional and can help:

- In code: see the **PROXY (OPTIONAL)** block at the top of `email_scraper.py` — set `USE_PROXY = True` and `PROXY_URL`.
- From request code: see the **PROXY (optional)** comment block in `retreiving.py`.
- From CLI: use `-p` or `-f` as in the examples above.
- Format: `http://user:pass@host:port` or `http://host:port`.

## Output

Emails are saved to `emails.csv` (or your custom file) with columns:
- `email` - The extracted email address
- `website` - The page title where the email was found
