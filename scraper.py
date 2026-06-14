import re
import time

from bs4 import BeautifulSoup
from urllib.parse import urljoin
from datetime import datetime


# --------------------------------------------------
# Pobieranie strony (wersja synchroniczna testowa)
# --------------------------------------------------

import requests


def get_soup(url):

    headers = {

        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/137.0 Safari/537.36"
        )

    }

    response = requests.get(
        url,
        headers=headers,
        timeout=30
    )

    response.raise_for_status()

    # Ensure requests uses the best-detected encoding (helps with Polish characters)
    # requests may default to ISO-8859-1 for some servers; use apparent_encoding when available.
    try:
        if not response.encoding or response.encoding.lower() in ("iso-8859-1", "latin-1"):
            response.encoding = response.apparent_encoding or 'utf-8'
    except Exception:
        response.encoding = 'utf-8'

    return BeautifulSoup(response.text, "html.parser")


# --------------------------------------------------
# Nazwa witryny
# --------------------------------------------------

def extract_site_name(soup):

    meta = soup.find("meta", property="og:site_name")

    if meta and meta.get("content"):
        return meta["content"].strip()

    if soup.title:
        return soup.title.get_text(strip=True)

    h1 = soup.find("h1")

    if h1:
        return h1.get_text(strip=True)

    return None


# --------------------------------------------------
# E-mail
# --------------------------------------------------

EMAIL_REGEX = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    re.IGNORECASE
)


def extract_emails(soup):

    emails = set()

    # text visible na stronie
    text = soup.get_text(" ")
    emails.update(EMAIL_REGEX.findall(text))

    # linki mailto:
    for tag in soup.find_all(href=True):
        href = tag["href"].strip()
        if href.lower().startswith("mailto:"):
            addr_part = href[7:]
            addr_part = addr_part.split("?")[0].strip()
            emails.update(EMAIL_REGEX.findall(addr_part))

    # dodatkowy fallback: wszystkie adresy w HTML, także w atrybutach
    emails.update(EMAIL_REGEX.findall(str(soup)))

    return sorted({email.strip() for email in emails})


# --------------------------------------------------
# Telefony
# --------------------------------------------------

def extract_phones(soup):

    text = soup.get_text(" ")

    matches = re.findall(
        r"\+?\d[\d\s\-()]{7,}\d",
        text
    )

    phones = set()

    for phone in matches:

        digits = re.sub(r"\D", "", phone)

        if digits.startswith("48") and len(digits) == 11:
            digits = digits[2:]

        if digits.startswith("0") and len(digits) == 10:
            digits = digits[1:]

        if len(digits) == 9:

            formatted = f"{digits[:3]} {digits[3:6]} {digits[6:]}"

            phones.add(formatted)

    return sorted(phones)


# --------------------------------------------------
# Ilustracje
# --------------------------------------------------

def extract_images(soup, url):

    images = []
    visited = set()

    def add_image(src):
        if not src:
            return

        absolute = urljoin(url, src.strip())

        if absolute not in visited:
            visited.add(absolute)
            images.append(absolute)

    meta = soup.find("meta", property="og:image")

    if meta and meta.get("content"):
        add_image(meta["content"])

    for img in soup.find_all("img"):
        add_image(img.get("src") or img.get("data-src"))

    return images


def extract_image(soup, url):
    images = extract_images(soup, url)
    return images[0] if images else None
def extract_addresses(soup):

    addresses = []
    visited = set()

    # Priorytetowe miejsca wystÄ™powania adresĂłw
    selectors = [
        "address",
        "footer",
        ".contact",
        ".contacts",
        ".kontakt",
        "#contact",
        "#kontakt",
        ".footer"
    ]

    for selector in selectors:

        blocks = soup.select(selector)

        for block in blocks:

            text = block.get_text("\n", strip=True)

            lines = [
                re.sub(r"\s+", " ", line).strip()
                for line in text.split("\n")
                if line.strip()
            ]

            for i, line in enumerate(lines):

                # szukamy kodu pocztowego
                if re.search(r"\d{2}-\d{3}", line):

                    address = line

                    # poprzednia linia czÄ™sto zawiera ulicÄ™
                    if i > 0:

                        prev = lines[i - 1]

                        if re.search(
                            r"(ul\.|al\.|aleja|plac|pl\.|os\.)",
                            prev,
                            re.IGNORECASE
                        ):
                            address = prev + ", " + address

                    # odrzucamy wpisy z NIP/KRS/REGON
                    upper = address.upper()

                    if (
                        "NIP" in upper
                        or "REGON" in upper
                        or "KRS" in upper
                        or "VAT" in upper
                    ):
                        continue

                    address = re.sub(r"\s+", " ", address).strip()

                    if address not in visited:
                        visited.add(address)
                        addresses.append(address)

    # --------------------------------------------------
    # Fallback - analiza caĹ‚ego tekstu strony
    # --------------------------------------------------

    if not addresses:

        text = soup.get_text("\n", strip=True)

        pattern = (
            r"(ul\.|al\.|aleja|plac|pl\.|os\.)"
            r".{0,60}?"
            r"\d{2}-\d{3}"
            r".{0,40}"
        )

        matches = re.finditer(
            pattern,
            text,
            re.IGNORECASE | re.DOTALL
        )

        for match in matches:

            addr = re.sub(
                r"\s+",
                " ",
                match.group(0)
            ).strip()

            if addr not in visited:
                visited.add(addr)
                addresses.append(addr)

    return addresses
   
    
# --------------------------------------------------
# Parser HTML (kluczowy element pod asyncio)
# --------------------------------------------------

def parse_html(soup, url):

    images = extract_images(soup, url)

    return {

        "site_name": extract_site_name(soup),

        "url": url,

        "emails": extract_emails(soup),

        "phones": extract_phones(soup),

        "image": images[0] if images else None,

        "images": images,

        "addresses": extract_addresses(soup),

        "timestamp": datetime.now().isoformat()
    }


# --------------------------------------------------
# Funkcja testowa (sync scraper)
# --------------------------------------------------

def scrape_site(url):

    start = time.perf_counter()

    soup = get_soup(url)

    result = parse_html(soup, url)

    elapsed = time.perf_counter() - start

    result["metadata"] = {

        "scrape_time": round(elapsed, 3),

        "engine": "sync"

    }

    return result


# --------------------------------------------------
# Test lokalny
# --------------------------------------------------

if __name__ == "__main__":

    urls = [

        "https://latocha.pl/",
        "https://gryfkartuzy.pl/"

    ]

    for url in urls:

        print("\n" + "=" * 60)

        try:

            data = scrape_site(url)

            for k, v in data.items():
                print(f"{k}: {v}")

        except Exception as e:

            print(f"BĹ‚Ä…d dla {url}")
            print(e)
