"""Sentinel AI. Default mode opens only the read-only dashboard."""
import argparse
import threading
import time
from config import ROOT, PORT, MODEL


def load_bundle():
    import joblib
    from ml.scoring import FEATURES
    path = ROOT / "artifacts/step6.joblib"
    if not path.is_file():
        raise RuntimeError(f"Missing {path}. Run python sentinel/train.py first.")
    bundle = joblib.load(path)
    if list(bundle["features"]) != list(FEATURES) or bundle["name"] != "RandomForest":
        raise ValueError("This demo expects your Step 6 RandomForest artifact.")
    return bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--demo",action="store_true",help="Run the two-crash lab with dashboard")
    modes.add_argument("--self-test",action="store_true",help="Test without Docker or Ollama")
    parser.add_argument("--port",type=int,default=PORT)
    args = parser.parse_args()
    if args.self_test:
        from tests.policy import self_test
        self_test(load_bundle())
        import unittest
        suite = unittest.defaultTestLoader.loadTestsFromName("tests.integration")
        if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
            raise SystemExit(1)
        return
    import uvicorn
    from backend.api import app
    server = uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=args.port,access_log=False))
    if not args.demo:
        return server.run()
    import ollama
    from agent.lab import Lab, docker, history, vector
    bundle = load_bundle()
    client = ollama.Client(host="http://127.0.0.1:11434",timeout=180)
    docker("info","--format","{{.ServerVersion}}")
    client.show(MODEL)
    vector(client,"query","health check")
    if not history(ROOT):
        print("First run. No prior incidents. Retrieval starts after a successful run.")
    worker=threading.Thread(target=server.run,daemon=True)
    worker.start()
    try:
        for _ in range(100):
            if server.started:
                break
            if not worker.is_alive():
                break
            time.sleep(.1)
        if not server.started:
            raise RuntimeError("Dashboard unavailable. Try --port 8015")
        print(f"Dashboard http://127.0.0.1:{args.port}",flush=True)
        Lab(ROOT,bundle,client).execute()
        print("Lab complete. Dashboard remains open until Ctrl+C.",flush=True)
        while worker.is_alive():
            worker.join(.5)
    finally:
        server.should_exit=True
        worker.join(5)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped.")
    except Exception as exc:
        raise SystemExit(f"Stopped ({type(exc).__name__}) {exc}") from None
