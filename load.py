"""Run inside the demo namespace."""
import time
from urllib.request import urlopen
from concurrent.futures import ThreadPoolExecutor

def hit():
    with urlopen("http://workload:8080/", timeout=3) as r:
        r.read()

with ThreadPoolExecutor(12) as pool:
    for rate in [5, 10, 20, 35, 50, 65, 50, 30, 10, 5]:
        start = time.monotonic()
        jobs = []
        for i in range(rate*20):
            jobs.append(pool.submit(hit))
            time.sleep(max(0, start+(i+1)/rate-time.monotonic()))
        print(rate, "rps requested,", sum(j.exception() is not None for j in jobs), "errors", flush=True)
