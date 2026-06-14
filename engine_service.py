
import time
import multiprocessing

from workers import run_workers

from database import (
    get_next_job,
    finish_job,
    fail_job,
    insert_many
)

CHECK_INTERVAL = 5

DEFAULT_PROCESSES = multiprocessing.cpu_count()

print("===================================")
print(" Engine Service uruchomiony")
print("===================================")

while True:

    try:

        job = get_next_job()

        if job is None:

            print("Brak oczekujących zadań...")

            time.sleep(CHECK_INTERVAL)

            continue

        job_id = job["_id"]

        urls = job["urls"]

        print(f"\nNowe zadanie: {job_id}")

        print(f"Liczba URL: {len(urls)}")

        result = run_workers(

            urls,

            processes=DEFAULT_PROCESSES

        )

        saved_sites = 0

        if result["results"]:

            inserted_ids = insert_many(
                result["results"]
            )

            saved_sites = len(inserted_ids)

        finish_job(

            job_id,

            saved_sites=saved_sites

        )

        print(

            f"Zakończono zadanie. "

            f"Zapisano {saved_sites} rekordów."

        )

    except Exception as e:

        print(

            "Błąd silnika:",

            e

        )

        try:

            fail_job(

                job_id,

                str(e)

            )

        except:

            pass

        time.sleep(5)



