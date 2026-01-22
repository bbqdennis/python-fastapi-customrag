#!/bin/bash
script="$0"
basename="$(dirname "$script")"
echo "Script name $script resides in $basename directory."

cd "${basename}"

. venv/bin/activate

export MONGO_URI="${MONGO_URI:-YOUR_MONGO_URI}"
export MONGO_DB="${MONGO_DB:-customrag}"
export MONGO_COLLECTION="${MONGO_COLLECTION:-documents}"
export AI_ENABLED="${AI_ENABLED:-true}"
export AI_PROVIDER="${AI_PROVIDER:-gemini}"
export AI_API_KEY="${AI_API_KEY:-YOUR_AI_API_KEY}"
export AI_MODEL="${AI_MODEL:-gemini-flash-lite-latest}"

uvicorn app:app --reload
