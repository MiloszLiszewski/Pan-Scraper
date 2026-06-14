import asyncio
import aiohttp
import time
import multiprocessing as mp

from bs4 import BeautifulSoup
from scraper import parse_html


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/137.0 Safari/537.36"
    )
}

# --------------------------------------------------
# ASYNC WORKER
# --------------------------------------------------

async def fetch(session, url, semaphore):
    async with semaphore:
        try:
            async with session.get(url) as response:
                response.raise_for_status()
                # Read raw bytes and decode using the response charset when available.
                # Fallback to utf-8 and replace invalid bytes to preserve Polish characters.
                body = await response.read()
                encoding = response.charset or 'utf-8'
                try:
                    html = body.decode(encoding, errors='replace')
                except Exception:
                    html = body.decode('utf-8', errors='replace')

                soup = BeautifulSoup(html, "html.parser")
                return parse_html(soup, url)

        except Exception as e:
            return {
                "url": url,
                "error": str(e)
            }


async def scrape_all_async(urls, concurrency=10):

    if not urls:
        return [], []

    timeout = aiohttp.ClientTimeout(total=30)
    semaphore = asyncio.Semaphore(concurrency)

    async with aiohttp.ClientSession(
        headers=HEADERS,
        timeout=timeout
    ) as session:

        tasks = [fetch(session, url, semaphore) for url in urls]
        results = await asyncio.gather(*tasks)

    valid = [r for r in results if r and "error" not in r]
    errors = [r for r in results if r and "error" in r]

    return valid, errors


def run_async(urls):
    return asyncio.run(scrape_all_async(urls))


# --------------------------------------------------
# PROCESS WORKER
# --------------------------------------------------

def worker(url_chunk, return_dict, pid):

    start = time.perf_counter()

    results, errors = run_async(url_chunk)

    return_dict[pid] = {
        "results": results,
        "errors": errors,
        "count": len(results),
        "error_count": len(errors),
        "time": round(time.perf_counter() - start, 3),
        "urls": len(url_chunk)
    }


# --------------------------------------------------
# CHUNKING
# --------------------------------------------------

def chunkify(urls, n):
    size = max(1, len(urls) // n)
    return [urls[i:i + size] for i in range(0, len(urls), size)]


# --------------------------------------------------
# MAIN ENGINE (HYBRID)
# --------------------------------------------------

def scrape_all(urls, processes=4):

    manager = mp.Manager()
    return_dict = manager.dict()

    chunks = chunkify(urls, processes)

    jobs = []

    start_total = time.perf_counter()

    for i, chunk in enumerate(chunks):
        p = mp.Process(
            target=worker,
            args=(chunk, return_dict, i)
        )
        jobs.append(p)
        p.start()

    for p in jobs:
        p.join()

    # --------------------------------------------------
    # AGGREGATION
    # --------------------------------------------------

    all_results = []
    all_errors = []
    process_info = []

    for pid, data in return_dict.items():
        all_results.extend(data["results"])
        all_errors.extend(data["errors"])

        process_info.append({
            "pid": pid,
            "time": data["time"],
            "urls": data["urls"]
        })

    return {
        "results": all_results,
        "errors": all_errors,
        "count": len(all_results),
        "error_count": len(all_errors),
        "processes": process_info,
        "time": round(time.perf_counter() - start_total, 3),
        "engine": "multiprocessing + asyncio"
    }


# --------------------------------------------------
# TEST
# --------------------------------------------------

if __name__ == "__main__":

    urls = [
        "https://latocha.pl/",
        "https://gryfkartuzy.pl/",
        "https://trans-euro.pl/pomorskie/firma-transportowa-starogard-gdanski/"
    ]

    result = scrape_all(urls)

    print(result["time"])
    print(result["count"])
    print(result["error_count"])

