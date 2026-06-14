
from flask import Flask, render_template, request, redirect
import multiprocessing
import os

from database import (
    add_job,
    get_all,
    get_stats,
    search_by_name,
    clear_collection,
    get_jobs
)

app = Flask(__name__)

DEFAULT_PROCESSES = multiprocessing.cpu_count()

# --------------------------------------------------
# Strona Główna
# --------------------------------------------------

@app.route("/", methods=["GET", "POST"])
def index():

    message = None

    if request.method == "POST":

        raw_urls = request.form.get("urls", "")

        urls = [

            url.strip()

            for url in raw_urls.splitlines()

            if url.strip()

        ]

        if urls:
            job_id = add_job(urls)

            if job_id is None:
                message = "Nie udało się dodać zadania. Sprawdź połączenie z MongoDB."
            else:
                message = f"""
                Zadanie dodane do kolejki.
                Job ID: {job_id}
                URL count: {len(urls)}
                """

        else:

            message = "Nie podano ĹĽadnych adresĂłw URL."

    return render_template(

        "index.html",

        message=message,

        cpu_count=DEFAULT_PROCESSES

    )

# --------------------------------------------------
# Historia wyników
# --------------------------------------------------

@app.route("/history")
def history():

    data = get_all()

    return render_template(

        "history.html",

        data=data

    )

# --------------------------------------------------
# Kolejka zadań
# --------------------------------------------------

@app.route("/jobs")
def jobs():

    data = get_jobs()

    return render_template(

        "jobs.html",

        jobs=data

    )

# --------------------------------------------------
# Statystyki
# --------------------------------------------------

@app.route("/stats")
def stats():

    statistics = get_stats()

    return render_template(

        "stats.html",

        stats=statistics

    )

# --------------------------------------------------
# Wyszukiwanie
# --------------------------------------------------

@app.route("/search")
def search():

    phrase = request.args.get("q", "").strip()

    if phrase:

        data = search_by_name(phrase)

    else:

        data = []

    return render_template(

        "search.html",

        data=data,

        phrase=phrase

    )

# --------------------------------------------------
# Czyszczenie bazy
# --------------------------------------------------

@app.route("/clear")
def clear():

    clear_collection()

    return redirect("/")

# --------------------------------------------------
# Uruchomienie
# --------------------------------------------------

if __name__ == "__main__":

    app.run(

        host="0.0.0.0",

        port=5000,

        debug=os.getenv("FLASK_DEBUG", "0") == "1"

    )





