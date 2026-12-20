"""One controlled crash and one verified restart of a disposable local service."""
import csv
import time
import multiprocessing as mp
from http.server import BaseHTTPRequestHandler, HTTPServer
from http.client import HTTPConnection, HTTPException
from uuid import uuid4
from collector import collect_metrics


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == "/health" else 404)
        self.end_headers()
        if self.path == "/health":
            self.wfile.write(b"healthy")

    def log_message(self, *args):
        pass


def serve(port, ready):
    with HTTPServer(("127.0.0.1", port), Handler) as server:
        ready.send(server.server_port)
        ready.close()
        server.serve_forever()


def stop(child):
    if child.is_alive():
        child.terminate()
    child.join(2)
    if child.is_alive():
        child.kill()
        child.join()


def launch(port):
    reader, writer = mp.Pipe(duplex=False)
    child = mp.Process(target=serve, args=(port, writer), daemon=True)
    child.start()
    writer.close()
    try:
        if not reader.poll(5):
            raise TimeoutError("Server startup timed out")
        return child, reader.recv()
    except BaseException:
        stop(child)
        raise
    finally:
        reader.close()


def healthy(port):
    connection = HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        connection.request("GET", "/health")
        response = connection.getresponse()
        return response.status == 200 and response.read(32) == b"healthy"
    except (OSError, HTTPException):
        return False
    finally:
        connection.close()


def can_restart(failures, exited, attempts):
    return failures >= 3 and exited and attempts == 0


def run():
    child, port = launch(0)
    try:
        filename = f"metrics-{uuid4().hex[:8]}.csv"
        print(f"Local demo on port {port}. Recording {filename}")
        with open(filename, "x", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["timestamp", "cpu_pct", "mem_pct", "disk_pct", "phase", "healthy"])

            def sample(phase):
                data = collect_metrics()
                ok = healthy(port)
                writer.writerow([*data.values(), phase, int(ok)])
                file.flush()
                print(phase, "UP" if ok else "DOWN", "CPU", data["cpu_pct"], "%")
                return ok

            if not all(sample("baseline") for _ in range(2)):
                raise RuntimeError("Baseline failed. Aborting demo.")
            print("Simulating a crash of the demo process only")
            start = time.monotonic()
            stop(child)
            failures = attempts = 0
            for _ in range(3):
                failures = 0 if sample("incident") else failures + 1
            if not can_restart(failures, child.exitcode is not None, attempts):
                raise RuntimeError("Recovery blocked. Inspect manually.")
            attempts += 1
            print("Restarting the demo once on the same port")
            child, _ = launch(port)
            if not all(sample("verify") for _ in range(3)):
                raise RuntimeError("Verification failed. No more retries.")
            print(f"RECOVERED in {time.monotonic() - start:.2f}s (accelerated local test)")
    finally:
        stop(child)
        print("Demo stopped. CSV remains on disk.")


if __name__ == "__main__":
    mp.freeze_support()
    run()
