# CubeSat-01: Telemetry and Mission Control System

An educational CubeSat telemetry and ground station prototype developed using an ESP32, Python, React, and Three.js.

## Overview

CubeSat-01 demonstrates a satellite-style telemetry communication and monitoring system.

A physical ESP32 transmits telemetry packets over Wi-Fi to a Python-based ground station. The ground station processes incoming packets, validates data integrity, handles acknowledgements, monitors packet sequences, and records telemetry.

A web-based mission-control dashboard provides a visual interface for monitoring the system.

**Telemetry clarification:** The ESP32 communication pipeline is physically implemented. Temperature, battery percentage, and voltage measurements are currently software-generated simulations. Physical sensor integration remains future work.

## System Architecture

```text
ESP32
  |
  | Wi-Fi / TCP
  v
Python Ground Station
  |
  | Validation, ACKs,
  | packet monitoring
  v
Telemetry Processing
  |
  | WebSocket interface
  v
React Mission Control Dashboard
  |
  v
Three.js Visualization
```

## Project Components

### 1. Satellite Subsystem
- ESP32-based telemetry transmitter.
- JSON packet generation.
- Wi-Fi communication.
- Packet sequence generation.

### 2. Ground Station
- TCP telemetry reception.
- CRC32 integrity validation.
- Telemetry range validation.
- ACK handling.
- Duplicate and out-of-order packet handling.
- CSV logging.
- Fault-injection and recovery experiments.
- FIFO and priority scheduling benchmarks.

### 3. Telemetry Schema
- JSON telemetry contract.
- Data validation.
- Schema compatibility adapter.

### 4. Simulator
- Python telemetry simulation.
- WebSocket server and client.
- WebSocket framing and handshake implementation.

### 5. Mission Control Dashboard
- React and Vite frontend.
- Three.js spacecraft visualization.
- 3D Earth visualization.
- Spacecraft inspection views.
- Telemetry charts.
- Mission-control interface.

## Repository Structure

```text
CubeSat-01/
│
├── satellite/
├── ground_station/
├── schema/
├── simulator/
│
├── dashboard/
│   ├── src/
│   ├── public/
│   ├── package.json
│   ├── package-lock.json
│   └── README.md
│
├── .gitignore
└── README.md
```

## Technologies

- ESP32
- Python
- Arduino framework
- Wi-Fi and TCP/IP
- JSON
- CRC32
- WebSockets
- React
- Vite
- Three.js
- JavaScript
- CSS

## Development Status

Implemented:
- Physical ESP32 telemetry transmission.
- Python ground station.
- Packet validation and acknowledgement handling.
- Communication fault and recovery experiments.
- Scheduling benchmarks.
- Web-based mission-control dashboard.

Pending:
- Physical sensor integration.
- Hardware power monitoring.
- Physical enclosure and integration.
- Final system validation and documentation.

## Project Scope

CubeSat-01 is an educational engineering prototype. It demonstrates selected satellite telemetry, communication, ground station, and visualization concepts.

It is not a flight-qualified satellite and does not currently use an actual satellite radio link.
