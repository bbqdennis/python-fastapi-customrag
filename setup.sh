#!/bin/bash
script="$0"
basename="$(dirname "$script")"
echo "Script name $script resides in $basename directory."

# go to the sdk directory first
cd "${basename}"

python3 -m venv venv
. venv/bin/activate
pip install --upgrade pip
pip3 install -r requirements.txt
