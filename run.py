"""Convenience launcher for the Automated ML & Prescriptive Analytics Engine."""

import uvicorn

if __name__ == "__main__":
    print("\nStarting Automated ML & Prescriptive Analytics Engine...")
    print("Open http://127.0.0.1:8000 in your browser.\n")
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=False)
