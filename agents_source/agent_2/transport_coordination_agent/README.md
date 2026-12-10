# Transport Coordination Agent — Bus, Train & Metro Sync

Coordinates buses (BMTC/feeder), suburban/intercity trains (KSR/SMVT), and rapid metro lines (Namma Metro Purple/Green/Yellow) across multi-modal interchange hubs.

## Features
- **Multi-Modal Transfer Slack & Conflict Engine (`coord_engine.py`)**: Computes arrival/walk/departure slack across Rail, Metro, and Bus handoffs.
- **Autonomous Sync Optimizer**: Applies real-time departure holds, express bay swaps, bus phase shifts, and standby bus bridges to prevent missed connections.
- **SQLite Coordination Ledger (`coord_state.db`)**: Logs disruptions, operator overrides, and passenger-minutes saved.
- **Interactive HTML5 Canvas Control Room (`web/index.html`)**: Animated Rail + Metro + Bus vehicles, hub status rings, and 1-click `+4.5m Delay` resilience testing.

## Quick Start
```bash
python main.py --scenario rail_delay_cascade
python -m unittest discover -s tests -v
```
