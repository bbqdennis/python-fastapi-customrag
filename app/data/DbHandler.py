from pymongo.mongo_client import MongoClient

from data.Settings import MONGO_COLLECTION, MONGO_DB, MONGO_URI


class DbHandler:
    def __init__(self) -> None:
        print(f"[DbHandler] Connecting to MongoDB: {MONGO_URI}")
        self._client = MongoClient(MONGO_URI)
        try:
            self._client.admin.command("ping")
        except Exception as exc:
            raise RuntimeError("MongoDB connection failed") from exc
        print("[DbHandler] MongoDB ping ok")
        self._db = self._client[MONGO_DB]
        print(f"[DbHandler] Using database: {MONGO_DB}")

    def get_collection(self):
        print(f"[DbHandler] Using collection: {MONGO_COLLECTION}")
        return self._db[MONGO_COLLECTION]
