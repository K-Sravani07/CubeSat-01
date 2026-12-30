
from collections import deque


normal_queue = deque()
critical_queue = deque()


def add_packet(packet_id, priority):
    packet = {
        "packet_id": packet_id,
        "priority": priority
    }

    if priority == "CRITICAL":
        critical_queue.append(packet)
    else:
        normal_queue.append(packet)


def get_next_packet():
    if critical_queue:
        return critical_queue.popleft()

    if normal_queue:
        return normal_queue.popleft()

    return None


# Simulate telemetry generated during an outage
add_packet(1, "NORMAL")
add_packet(2, "NORMAL")
add_packet(3, "NORMAL")
add_packet(4, "NORMAL")
add_packet(5, "CRITICAL")

print("TRANSMISSION ORDER")


while True:
    packet = get_next_packet()

    if packet is None:
        break

    print(
        f"Packet #{packet['packet_id']} "
        f"| Priority: {packet['priority']}"
    )
