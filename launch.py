"""Local launcher. Optionally open a browser once Uvicorn is listening."""
import socket
import threading
import time
import webbrowser
import uvicorn

def open_browser():
    for _ in range(60):
        try:
            with socket.create_connection(("127.0.0.1",8000),timeout=.2):
                webbrowser.open("http://127.0.0.1:8000")
                return
        except OSError:
            time.sleep(.25)

if __name__=="__main__":
    threading.Thread(target=open_browser,daemon=True).start()
    uvicorn.run("main:app",host="127.0.0.1",port=8000)
