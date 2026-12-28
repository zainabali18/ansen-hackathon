"""Run with: python -m shopfront  (set DEFENSE_LEVEL=0/1/2; needs ANTHROPIC_API_KEY).

Runs on port 8002 by default so it can sit alongside PeopleDesk (8000) and MeridianIT (8001).
"""
import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run("shopfront.app:app", host="127.0.0.1", port=int(os.getenv("PORT", "8002")))
