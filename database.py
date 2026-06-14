from pymongo import MongoClient, ReturnDocument
from pymongo.errors import DuplicateKeyError, ConnectionFailure
from datetime import datetime
import os
import time

# --------------------------------------------------
# Konfiguracja
# --------------------------------------------------

MONGO_URI = os.getenv("MONGO_URI", "mongodb://mongodb:27017")
DB_NAME = "scraper_db"

# --------------------------------------------------
# PoĹ‚Ä…czenie z MongoDB
# --------------------------------------------------

client = None
db = None
collection = None
jobs = None


def connect(retries=10, delay=2):
    """Bezpieczne połączenie z MongoDB z ponawianiem przy starcie kontenerów."""
    global client, db, collection, jobs

    for attempt in range(1, retries + 1):
        try:
            client = MongoClient(
                MONGO_URI,
                serverSelectionTimeoutMS=5000
            )

            client.admin.command("ping")

            db = client[DB_NAME]
            collection = db["sites"]
            jobs = db["jobs"]

            collection.create_index("url", unique=True)
            jobs.create_index("status")
            jobs.create_index("created_at")

            print("Połączono z MongoDB.")
            return True

        except Exception as e:
            print(f"Mongo ERROR (attempt {attempt}/{retries}):", e)
            client = None
            db = None
            collection = None
            jobs = None

            if attempt < retries:
                time.sleep(delay)

    return False

# automatyczne poĹ‚Ä…czenie przy starcie importu
connect()

# --------------------------------------------------
# JOBS (kolejka zadań)
# --------------------------------------------------

def add_job(urls):
    if jobs is None:
        return None

    job = {
        "urls": urls,
        "urls_count": len(urls),
        "status": "pending",
        "created_at": datetime.now(),
        "started_at": None,
        "finished_at": None,
        "saved_sites": 0,
        "error": None
    }

    return jobs.insert_one(job).inserted_id


def get_next_job():
    if jobs is None:
        return None

    return jobs.find_one_and_update(
        {"status": "pending"},
        {
            "$set": {
                "status": "running",
                "started_at": datetime.now()
            }
        },
        return_document=ReturnDocument.AFTER
    )


def finish_job(job_id, saved_sites=0):
    if jobs is None:
        return

    jobs.update_one(
        {"_id": job_id},
        {
            "$set": {
                "status": "done",
                "finished_at": datetime.now(),
                "saved_sites": saved_sites,
                "error": None
            }
        }
    )


def fail_job(job_id, error="Unknown error"):
    if jobs is None:
        return

    jobs.update_one(
        {"_id": job_id},
        {
            "$set": {
                "status": "failed",
                "finished_at": datetime.now(),
                "error": error
            }
        }
    )


def get_jobs():
    if jobs is None:
        return []

    return list(
        jobs.find({}, {"_id": 0}).sort("created_at", -1)
    )

# --------------------------------------------------
# DANE (sites)
# --------------------------------------------------

def insert_one(document):
    if collection is None or document is None:
        return None

    try:
        return collection.insert_one(document).inserted_id

    except DuplicateKeyError:
        print("Duplikat URL:", document.get("url"))
        return None


def insert_many(documents):
    if collection is None:
        return []

    inserted = []

    for doc in documents:
        res = insert_one(doc)
        if res:
            inserted.append(res)

    return inserted


def get_all(limit=None):
    if collection is None:
        return []

    q = collection.find({}, {"_id": 0})

    if limit:
        q = q.limit(limit)

    return list(q)


def search_by_name(name):
    if collection is None:
        return []

    pattern = {"$regex": name, "$options": "i"}

    return list(
        collection.find(
            {
                "$or": [
                    {"site_name": pattern},
                    {"url": pattern},
                    {"emails": pattern},
                    {"phones": pattern},
                    {"addresses": pattern},
                    {"image": pattern},
                    {"images": pattern}
                ]
            },
            {"_id": 0}
        )
    )
# --------------------------------------------------
# STATYSTYKI (szybsza wersja)
# --------------------------------------------------

def get_stats():
    if collection is None:
        return {
            "sites": 0,
            "emails": 0,
            "phones": 0,
            "addresses": 0,
            "images": 0
        }

    return {
        "sites": collection.count_documents({}),
        "emails": sum(len(x.get("emails", [])) for x in collection.find({}, {"emails": 1})),
        "phones": sum(len(x.get("phones", [])) for x in collection.find({}, {"phones": 1})),
        "addresses": sum(len(x.get("addresses", [])) for x in collection.find({}, {"addresses": 1})),
        "images": sum(len(x.get("images") or ([x.get("image")] if x.get("image") else [])) for x in collection.find({}, {"images": 1, "image": 1}))
    }

# --------------------------------------------------
# CLEAR
# --------------------------------------------------

def clear_collection():
    if collection is None:
        return None

    result = collection.delete_many({})

    if jobs is not None:
        jobs.delete_many({})

    return result





