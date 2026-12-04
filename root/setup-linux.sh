#!/bin/bash
# One-time setup on Linux (Debian/Ubuntu). Run from the project folder (root/).
set -e
cd "$(dirname "$0")"
echo "== system libraries for PDF output =="
sudo apt-get update -qq
sudo apt-get install -y -qq python3-pip python3-venv \
  libpango-1.0-0 libpangoft2-1.0-0 libcairo2 libgdk-pixbuf-2.0-0 libffi-dev fonts-liberation
echo "== python packages =="
pip install --break-system-packages -q ortools pyyaml weasyprint
echo "== self-test =="
python3 -c "import ortools, yaml, weasyprint; print('  imports OK')"
python3 -c "
import json; d=json.load(open('build/deck.json'))
n=len(d['aircraft'])+len(d['runways'])+len(d['captains'])+len(d['first_officers'])
assert len(d['solution'])==32 and n==120, 'deck.json damaged in transfer'
print(f'  deck OK: {len(d[\"solution\"])} flights, {n} cards')"
mkdir -p build/print/art
echo
echo "Ready. Run ./run.sh to build the printables."
