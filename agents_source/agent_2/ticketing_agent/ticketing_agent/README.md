# Ticketing Agent — AI Agents in Public Transportation

Agent responsibility: **handles automated ticket booking**.

## Features
- Route search (origin → destination, sorted by departure)
- Fare quotes with passenger categories (adult / student 50% / senior 40% off)
- Booking with seat-capacity checks (max 6 seats per booking)
- Cancellation with refunds (100% if >24h before departure, 50% otherwise)
- Simple natural-language interface and interactive CLI

## Run
```
python main.py
python -m unittest discover -s tests -v
```

## Example
```
> search from Central to Airport
> book 2 tickets for Asha from Central to Airport as student
> cancel BK00001
```

Pure Python 3.9+, no external dependencies.

## Layout
- `ticketing_agent/models.py` — Route, Booking dataclasses
- `ticketing_agent/agent.py` — TicketingAgent logic
- `main.py` — CLI
- `tests/test_agent.py` — unit tests
