"""Compare replica targets with a three-step startup delay on one synthetic trace."""
from math import ceil, sin, pi
from server import predict

def compare(model):
    trace = [45 + 40*sin(i*pi/30) for i in range(192)]
    shortfall = spare = 0
    for i in range(11, len(trace)-3):
        target = max(trace[i], model(trace[:i+1]))
        capacity = 10 * min(10, max(1, ceil(target/10)))
        delta = capacity - trace[i+3]
        shortfall += max(-delta, 0)*10
        spare += max(delta, 0)*10
    return round(shortfall), round(spare)

if __name__ == "__main__":
    print("policy,unserved_requests,unused_request_capacity")
    print("reactive", *compare(lambda v: v[-1]), sep=",")
    print("trend", *compare(predict), sep=",")
    import sys
    if "--transformer" in sys.argv:
        from model import load
        print("transformer", *compare(load()), sep=",")
