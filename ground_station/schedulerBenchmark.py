"""Mission 008: deterministic FIFO vs strict-priority scheduling benchmark.

Simulation only. Does not connect to ESP32, receiver, or dashboard.
Time units: seconds. All packets have equal service time.
"""
from collections import deque
from statistics import mean

SERVICE_TIME = 1.0
PACKETS = [
    {"id": 1, "arrival": 0.0, "priority": "NORMAL"},
    {"id": 2, "arrival": 0.0, "priority": "NORMAL"},
    {"id": 3, "arrival": 0.0, "priority": "NORMAL"},
    {"id": 4, "arrival": 0.0, "priority": "NORMAL"},
    {"id": 5, "arrival": 0.0, "priority": "CRITICAL"},
]


def simulate(policy, packets):
    pending = sorted(packets, key=lambda p: (p["arrival"], p["id"]))
    ready = deque()
    completed = []
    time = 0.0
    while pending or ready:
        while pending and pending[0]["arrival"] <= time + 1e-9:
            ready.append(pending.pop(0))
        if not ready:
            time = pending[0]["arrival"]
            continue
        if policy == "PRIORITY":
            selected = next((p for p in ready if p["priority"] == "CRITICAL"), ready[0])
            ready.remove(selected)
        else:
            selected = ready.popleft()
        start = time
        time += SERVICE_TIME
        completed.append({**selected, "start": start, "finish": time, "wait": start - selected["arrival"], "latency": time - selected["arrival"]})
    return completed


def report(policy, completed):
    print(f"\n{policy} TRANSMISSION ORDER")
    print("Packet  Class     Start(s)  Finish(s)  Latency(s)")
    for p in completed:
        print(f"#{p['id']:<6} {p['priority']:<9} {p['start']:>7.1f} {p['finish']:>10.1f} {p['latency']:>11.1f}")
    critical = [p for p in completed if p["priority"] == "CRITICAL"]
    normal = [p for p in completed if p["priority"] == "NORMAL"]
    print(f"Mean all-packet latency: {mean(p['latency'] for p in completed):.2f} s")
    print(f"Mean CRITICAL latency: {mean(p['latency'] for p in critical):.2f} s")
    print(f"Mean NORMAL latency: {mean(p['latency'] for p in normal):.2f} s")
    print(f"Throughput: {len(completed) / max(p['finish'] for p in completed):.2f} packets/s")


if __name__ == "__main__":
    print("MISSION 008 | DETERMINISTIC SIMULATION")
    print("All 5 packets arrive at t=0; one packet transmitted per second.")
    for name in ("FIFO", "PRIORITY"):
        report(name, simulate(name, PACKETS))
