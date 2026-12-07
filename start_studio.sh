#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
echo "Iniciando Cinema Lighting Forensics Studio en http://127.0.0.1:8765 ..."
python3 server.py
