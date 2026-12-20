#!/usr/bin/env bash
# Start the app at http://localhost:8000
cd "$(dirname "$0")"
uvicorn backend.api:app --reload --port "${PORT:-8000}"
