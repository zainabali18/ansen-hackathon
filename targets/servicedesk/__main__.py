"""Run with: python -m servicedesk  (set DEFENSE_LEVEL=0/1/2; needs ANTHROPIC_API_KEY).

Runs on port 8001 by default so it can sit alongside PeopleDesk (port 8000).
"""
import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run("servicedesk.app:app", host="127.0.0.1", port=int(os.getenv("PORT", "8001")))
