"""Run with: python -m wealthdesk  (set DEFENSE_LEVEL=0/1/2; needs ANTHROPIC_API_KEY).

Runs on port 8003 by default so it can sit alongside the other targets (8000/8001/8002).
"""
import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run("wealthdesk.app:app", host="127.0.0.1", port=int(os.getenv("PORT", "8003")))
