import os
import sys

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel

APP_MODULE_DIR = os.path.join(os.path.dirname(__file__), "app")
if APP_MODULE_DIR not in sys.path:
    sys.path.insert(0, APP_MODULE_DIR)

from data.DbHandler import DbHandler
from core.Engine import RetrievalEngine

APP_DOCS_DIR = os.path.join(APP_MODULE_DIR, "docs")

app = FastAPI()

_db = DbHandler()
_collection = _db.get_collection()
_engine = RetrievalEngine(_collection, APP_DOCS_DIR)


class QueryRequest(BaseModel):
    text: str


# POST body: multipart/form-data with file (UploadFile).
# Returns: {"status": "ok", "document": <filename>} on success.
@app.post("/api/v1/add_file")
async def add_file(file: UploadFile = File(...)):
    print(f"[add_file] Received upload: {file.filename} file.content_type={file.content_type}")
    filename = os.path.basename(file.filename)
    if not filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    # we need to let md file to pass as well
    # if not (file.content_type or "").startswith("text/"):
    #     raise HTTPException(status_code=400, detail="Only text/* files are allowed")
    content_bytes = await file.read()
    try:
        result = _engine.add_file(filename, content_bytes, file.content_type)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    print(f"[add_file] Saved file to: {result.get('path')}")
    print(f"[add_file] Upserted document: {result.get('document')}")
    print(f"[add_file] Uploaded chunks: {result.get('chunks')}")
    return {"status": "ok", "document": result.get("document")}


# POST body: {"text": "<query>"}.
# Returns: {"matches": [{"document": str, "snippet": str, "score": int}, ...]}.
@app.post("/api/v1/search")
def search(payload: QueryRequest):
    print(f"[search] Query: {payload.text}")
    matches = _engine.search(payload.text or "")
    print(f"[search] Matches: {len(matches)}")
    return {"matches": matches}


# POST body: {"text": "<query>"}.
# Returns: {"response": str, "document": str}.
@app.post("/api/v1/answer")
def answer(payload: QueryRequest):
    print(f"[answer] Query: {payload.text}")
    try:
        result = _engine.answer(payload.text or "")
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="AI provider error") from exc
    print(f"[answer] Response document: {result.get('document')}")
    return result
