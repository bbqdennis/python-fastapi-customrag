import os

MONGO_URI = os.getenv("MONGO_URI")
MONGO_DB = os.getenv("MONGO_DB", "customrag")
MONGO_COLLECTION = os.getenv("MONGO_COLLECTION", "documents")

AI_ENABLED = os.getenv("AI_ENABLED", "false").lower() in {"1", "true", "yes", "y"}
AI_PROVIDER = os.getenv("AI_PROVIDER")
AI_API_KEY = os.getenv("AI_API_KEY")
AI_MODEL = os.getenv("AI_MODEL")
