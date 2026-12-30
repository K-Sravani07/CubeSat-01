"""Mission 008-D: deterministic FIFO vs strict-priority fairness experiment.
Simulation only. Does not communicate with ESP32 or ground station.
"""
from dataclasses import dataclass

DURATION = 30  # one transmission completes each second
SERVICE_SECONDS = 1.0

@dataclass(frozen=True)
class Packet:
    packet_id: str
    kind: str
    arrival: float


def workload():
    packets = [Packet(f'N{i+1}', 'NORMAL', float(t)) for i, t in enumerate(range(0, 21, 4))]
    # CRITICAL packets arrive twice per second from 0.5 to 20.0 s.
    packets += [Packet(f'C{i+1}', 'CRITICAL', (i+1) * 0.5) for i in range(40)]
    return sorted(packets, key=lambda p: (p.arrival, p.packet_id))


def simulate(packets, policy):
    remaining = list(packets)
    completed = []
    for slot in range(DURATION):
        ready = [p for p in remaining if p.arrival <= slot]
        if not ready:
            continue
        if policy == 'FIFO':
            chosen = min(ready, key=lambda p: (p.arrival, p.packet_id))
        else:
            chosen = min(ready, key=lambda p: (p.kind != 'CRITICAL', p.arrival, p.packet_id))
        remaining.remove(chosen)
        completed.append((chosen, float(slot), float(slot) + SERVICE_SECONDS))
    return completed, remaining


def report(policy, packets):
    completed, remaining = simulate(packets, policy)
    normals = [(p, start, finish) for p, start, finish in completed if p.kind == 'NORMAL']
    criticals = [(p, start, finish) for p, start, finish in completed if p.kind == 'CRITICAL']
    normal_pending = [p for p in remaining if p.kind == 'NORMAL']
    critical_pending = [p for p in remaining if p.kind == 'CRITICAL']
    print(f'\n{policy} | 30-second observation window')
    print(f'  Delivered: {len(completed)} / {len(packets)} packets')
    print(f'  NORMAL delivered: {len(normals)} / 6')
    print(f'  CRITICAL delivered: {len(criticals)} / 40')
    print(f'  NORMAL still queued: {len(normal_pending)}')
    print(f'  CRITICAL still queued: {len(critical_pending)}')
    if normals:
        waits = [start - p.arrival for p, start, _ in normals]
        print(f'  Mean NORMAL wait (delivered only): {sum(waits)/len(waits):.2f} s')
        print(f'  Max NORMAL wait (delivered only): {max(waits):.2f} s')
    else:
        print('  NORMAL wait: no NORMAL packets delivered')
    if normal_pending:
        print(f'  Oldest pending NORMAL already waiting: {DURATION - min(p.arrival for p in normal_pending):.2f} s')
    print('  First 12 deliveries:', ' '.join(p.packet_id for p, _, _ in completed[:12]))
    return completed, remaining


def main():
    packets = workload()
    print('MISSION 008-D | FAIRNESS AND STARVATION SIMULATION')
    print('Identical workload for both policies: 6 NORMAL, 40 CRITICAL packets.')
    print('NORMAL arrives at t=0,4,8,12,16,20 s.')
    print('CRITICAL arrives every 0.5 s from t=0.5 through t=20 s.')
    print('One packet per second; non-preemptive; 30-second observation window.')
    print('Undelivered packets remain queued, not dropped. No ESP32/network timing.')
    fifo, _ = report('FIFO', packets)
    priority, _ = report('PRIORITY', packets)
    print('\nINTERPRETATION')
    print('Strict priority can postpone NORMAL traffic during sustained CRITICAL load.')
    print('A finite observation window demonstrates severe delay, not infinite starvation.')
    print('Compare NORMAL delivered and oldest pending NORMAL wait between policies.')


if __name__ == '__main__':
    main()
