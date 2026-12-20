"""Disposable loopback service. Fault controls are accessible only through stdin."""
import argparse
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BODY = b"sentinel-lab-2"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/health":
            self.send_error(404)
            return
        mode = self.server.mode
        if mode == "slow":
            time.sleep(0.8)
        self.send_response(503 if mode == "error" else 200)
        self.end_headers()
        self.wfile.write(BODY)

    def log_message(self, *args):
        pass


def serve(port):
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        server.mode = "normal"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        print(f"Serving http://127.0.0.1:{port}/health | normal, slow, error, crash", flush=True)
        try:
            while True:
                try:
                    command = input().strip().lower()
                except EOFError:
                    thread.join()
                    break
                if command == "crash":
                    print("Simulated exit", flush=True)
                    return 42
                if command in ("slow", "error", "normal"):
                    server.mode = command
                    print("Mode", command, flush=True)
                else:
                    print("Choose normal, slow, error or crash", flush=True)
        except KeyboardInterrupt:
            return 0
        finally:
            server.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    raise SystemExit(serve(parser.parse_args().port))
