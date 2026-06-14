import multiprocessing as mp
import time
import traceback

from engine import run_async




def worker(urls_chunk, output_queue, process_id):

    start = time.perf_counter()

    try:
        if not urls_chunk:
            output_queue.put({
                "process_id": process_id,
                "results": [],
                "errors": [],
                "urls_count": 0,
                "process_time": 0
            })
            return

        results, errors = run_async(urls_chunk)

        output_queue.put({
            "process_id": process_id,
            "results": results,
            "errors": errors,
            "urls_count": len(urls_chunk),
            "process_time": round(time.perf_counter() - start, 3)
        })

    except Exception as e:
        output_queue.put({
            "process_id": process_id,
            "results": [],
            "errors": [{"error": str(e), "trace": traceback.format_exc()}],
            "urls_count": len(urls_chunk),
            "process_time": round(time.perf_counter() - start, 3)
        })




def chunkify(urls, n_workers):
    if not urls:
        return []

    n_workers = min(n_workers, len(urls))

    chunk_size = (len(urls) + n_workers - 1) // n_workers

    return [
        urls[i:i + chunk_size]
        for i in range(0, len(urls), chunk_size)
    ]




def run_workers(urls, processes=4):

    start_total = time.perf_counter()

    chunks = chunkify(urls, processes)

    queue = mp.Queue()
    jobs = []

   
    for i, chunk in enumerate(chunks):

        p = mp.Process(
            target=worker,
            args=(chunk, queue, i)
        )

        jobs.append(p)
        p.start()

    
    results = []
    errors = []
    process_reports = []

    for _ in jobs:
        data = queue.get()

        results.extend(data["results"])
        errors.extend(data["errors"])

        process_reports.append({
            "process_id": data["process_id"],
            "process_time": data["process_time"],
            "urls_count": data["urls_count"]
        })

    
    for p in jobs:
        p.join()

    return {
        "results": results,
        "errors": errors,
        "total_count": len(results),
        "total_errors": len(errors),
        "processes": process_reports,
        "total_time": round(time.perf_counter() - start_total, 3),
        "engine": "multiprocessing + asyncio"
    }

