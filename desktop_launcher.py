import os
import sys
import threading
import time
import webbrowser
import uvicorn


def open_browser_when_ready(url: str):
    time.sleep(1.5)
    webbrowser.open(url)


if __name__ == "__main__":
    # Bind to 0.0.0.0 so Android APK / other mall counters on Wi-Fi/LAN can connect too
    host = os.getenv("OMNIPOS_HOST", "0.0.0.0")
    port = int(os.getenv("OMNIPOS_PORT", "8000"))
    browser_url = f"http://127.0.0.1:{port}"

    if getattr(sys, "frozen", False):
        os.chdir(os.path.dirname(sys.executable))

    threading.Thread(target=open_browser_when_ready, args=(browser_url,), daemon=True).start()

    from backend.main import app

    uvicorn.run(app, host=host, port=port, log_level="info")
