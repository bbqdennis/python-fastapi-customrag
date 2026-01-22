#!/bin/bash
script="$0"
basename="$(dirname "$script")"
echo "Script name $script resides in $basename directory."

cd "${basename}"

filepath="$1"

curl -F "file=@${filepath}" http://localhost:8000/api/v1/add_file
