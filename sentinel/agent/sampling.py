"""Keep collecting while waiting on local model requests. Only the main thread samples."""
import time
from concurrent.futures import ThreadPoolExecutor, wait


class SamplingClient:
    def __init__(self, client, sample, interval=2):
        self.client = client
        self.sample = sample
        self.interval = interval
        self.deadline = time.monotonic() + interval

    def call(self, method, kwargs):
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(method, **kwargs)
            while True:
                delay = max(0, self.deadline - time.monotonic())
                if wait([future], timeout=delay).done:
                    return future.result()
                self.deadline = time.monotonic() + self.interval
                self.sample()

    def chat(self, **kwargs):
        return self.call(self.client.chat, kwargs)

    def embed(self, **kwargs):
        return self.call(self.client.embed, kwargs)
