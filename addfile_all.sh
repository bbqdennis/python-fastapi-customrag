#!/bin/bash
script="$0"
basename="$(dirname "$script")"
echo "Script name $script resides in $basename directory."

cd "${basename}"

train_dir="./TRAINING"

if [ ! -d "${train_dir}" ]; then
  echo "TRAINING directory not found: ${train_dir}"
  exit 1
fi

for filepath in "${train_dir}"/*; do
  if [ -f "${filepath}" ]; then
    echo "Uploading: ${filepath}"
    curl -F "file=@${filepath}" http://localhost:8000/api/v1/add_file
    echo
  fi
done
