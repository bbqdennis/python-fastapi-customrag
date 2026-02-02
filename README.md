# Text Search API

## How to run
Python version: 3.11.8

1. Set up a MongoDB Atlas cluster first.
2. First-time setup:
   ```bash
   ./setup.sh
   ```
3. Open `startup.sh` and set the environment variables (at least `MONGO_URI`).
4. Start the API:
   ```bash
   ./startup.sh
   ```
5. Next time, just run `./startup.sh`.

## Environment variables
- `MONGO_URI` (example: `mongodb+srv://<user>:<password>@<cluster>/?appName=<app>`)
- `MONGO_DB` (default: `customrag`)
- `MONGO_COLLECTION` (default: `documents`)
- `AI_ENABLED` (default: `false`)
- `AI_PROVIDER` (required when `AI_ENABLED=true`; `mock`, `gemini`, or `local`)
- `AI_API_KEY` (optional)
- `AI_MODEL` (optional - `gemini-flash-lite-latest`, `gemini-3-flash-preview`)

## Curl examples
Use the provided scripts:

Add all file (pass all of your training file in the TRAINING folder):
```bash
./addfile_all.sh
```

Add a file (pass your training file path):
```bash
./addfile.sh /path/to/your/file.txt
```

Search (pass your query):
```bash
./search.sh "your query here"
```

Answer (pass your query):
```bash
./answer.sh "your query here"
```

Raw curl examples:
```bash
curl -F "file=@/path/to/file.txt" http://localhost:8000/api/v1/add_file
```

```bash
curl -X POST http://localhost:8000/api/v1/search \
  -H "Content-Type: application/json" \
  -d '{"text": "your query here"}'
```

```bash
curl -X POST http://localhost:8000/api/v1/answer \
  -H "Content-Type: application/json" \
  -d '{"text": "your query here"}'
```

Note: `add_file` currently assumes basic text files such as `.txt` and `.md`.
Note: `USE_STOPWORDS` in `app/core/Engine.py` is enabled by default; disable it if you want raw token matching.
Note: `USE_SANITIZE_RESPONSE` in `app/core/Engine.py` is enabled by default; disable it to return raw AI output.

## Why retrieval and generation are separated
Retrieval is deterministic and auditable, ensuring the system always returns relevant
snippets even without AI. Generation is optional and strictly constrained to that
retrieved context, which reduces hallucinations and keeps the system safe and testable.

## TODO
- Add support for additional file types (e.g., PDF, DOC, DOCX).
- Add API security (e.g., timestamp-based API key).
- Add Chinese tokenization support using jieba for better accuracy.
