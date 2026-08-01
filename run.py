"""
AION Workspace Desktop Launcher
Starts Python FastAPI backend server on 127.0.0.1:8080.
Use --gui to also open a native pywebview desktop window.
"""

import sys
import time
import socket
import threading
import uvicorn

PORT = 8080
HOST = "127.0.0.1"


def start_backend():
    """Run FastAPI Uvicorn server (blocking)."""
    from backend.main import app
    uvicorn.run(app, host=HOST, port=PORT, log_level="info")


def start_backend_thread():
    """Run FastAPI Uvicorn server in a background daemon thread."""
    thread = threading.Thread(target=start_backend, daemon=True)
    thread.start()
    return thread


def wait_for_server(timeout: float = 15.0) -> bool:
    """Poll until the backend accepts connections on HOST:PORT."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((HOST, PORT), timeout=1.0):
                return True
        except OSError:
            time.sleep(0.2)
    return False


def launch_desktop_window():
    """Launch native pywebview window (must run on main thread)."""
    if not wait_for_server():
        print(f"Warning: Backend did not become ready on http://{HOST}:{PORT}")
    try:
        import webview
        webview.create_window(
            title="AION Workspace - AI Document Intelligence Platform",
            url=f"http://{HOST}:{PORT}",
            width=1400,
            height=900,
            resizable=True
        )
        webview.start()
    except Exception as e:
        print(f"Desktop GUI window notice: {e}")


if __name__ == "__main__":
    print(f"Starting AION Workspace Server on http://{HOST}:{PORT}...")

    if "--gui" in sys.argv:
        # Backend runs in background thread; webview must own the main thread.
        start_backend_thread()
        launch_desktop_window()
    else:
        start_backend()
