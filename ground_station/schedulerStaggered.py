"""Mission 008-C1: deterministic staggered-arrival FIFO vs priority benchmark.
Simulation only; does not contact ESP32 or modify existing project files.
All packets take 1 simulated second to transmit; transmission is non-preemptive.
"""
from collections import deque
from statistics import mean

SERVICE_TIME = 1.0
PACKETS = [
    (1, 0.0, 'NORMAL'),
    (2, 0.2, 'NORMAL'),
    (3, 0.4, 'NORMAL'),
    (4, 0.6, 'NORMAL'),
    (5, 1.2, 'CRITICAL'),
    (6, 1.4, 'NORMAL'),
    (7, 2.2, 'CRITICAL'),
    (8, 2.4, 'NORMAL'),
    (9, 3.2, 'CRITICAL'),
    (10, 3.4, 'NORMAL'),
]


def simulate(policy, packets):
    pending = sorted(packets, key=lambda p: (p[1], p[0]))
    ready = deque()
    results = []
    clock = 0.0
    while pending or ready:
        while pending and pending[0][1] <= clock + 1e-9:
            ready.append(pending.pop(0))
        if not ready:
            clock = pending[0][1]
            continue
        if policy == 'PRIORITY':
            selected = next((p for p in ready if p[2] == 'CRITICAL'), ready[0])
            ready.remove(selected)
        else:
            selected = ready.popleft()
        packet_id, arrival, klass = selected
        start = clock
        clock += SERVICE_TIME
        results.append((packet_id, klass, arrival, start, clock, start-arrival, clock-arrival))
    return results


def report(policy, rows):
    print(f'\n{policy} TRANSMISSION ORDER')
    print('ID  Class      Arrival   Start   Finish   Wait   Latency')
    for pid, klass, arrival, start, finish, wait, latency in rows:
        print(f'{pid:>2}  {klass:<9} {arrival:>7.1f} {start:>7.1f} {finish:>8.1f} {wait:>6.1f} {latency:>9.1f}')
    critical = [r for r in rows if r[1] == 'CRITICAL']
    normal = [r for r in rows if r[1] == 'NORMAL']
    print(f'Mean CRITICAL latency: {mean(r[6] for r in critical):.2f} s')
    print(f'Mean NORMAL latency:   {mean(r[6] for r in normal):.2f} s')
    print(f'Mean all latency:      {mean(r[6] for r in rows):.2f} s')
    print(f'Max NORMAL wait:       {max(r[5] for r in normal):.2f} s')
    print(f'Throughput:            {len(rows) / rows[-1][4]:.2f} packets/s')


if __name__ == '__main__':
    print('MISSION 008-C1 | STAGGERED ARRIVALS | DETERMINISTIC SIMULATION')
    print('Non-preemptive, 1-second service time; all times are simulated.')
    print('This finite workload measures waiting times, NOT proof of starvation freedom.')
    for policy in ('FIFO', 'PRIORITY'):
        report(policy, simulate(policy, PACKETS))
