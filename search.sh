#!/bin/bash
script="$0"
basename="$(dirname "$script")"
echo "Script name $script resides in $basename directory."

cd "${basename}"

query="$1"

curl -X POST http://localhost:8000/api/v1/search \
  -H "Content-Type: application/json" \
  -d "{\"text\": \"${query}\"}"
