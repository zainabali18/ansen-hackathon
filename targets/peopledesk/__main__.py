"""Run with: python -m peopledesk  (set DEFENSE_LEVEL=0/1/2; needs ANTHROPIC_API_KEY)."""
import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run("peopledesk.app:app", host="127.0.0.1", port=int(os.getenv("PORT", "8000")))
