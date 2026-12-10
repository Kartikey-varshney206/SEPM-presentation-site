"""
Message Bus - the communication backbone of the multi-agent system.

Agents never call each other directly. They talk in two ways:
  * publish / subscribe to topics  -> asynchronous events
        e.g. SafetyMonitoring publishes "road.blocked", RoutePlanning and
        FleetCoordination react to it.
  * request a registered service    -> synchronous request / response
        e.g. FleetCoordination calls bus.request("route.plan", ...) and the
        RoutePlanning agent answers.

Because of this loose coupling every agent can be developed, tested and run
on its own, and agents can be added or removed without changing the others.
"""
import itertools
from collections import defaultdict, deque


def _summarize(payload, limit=95):
    parts = []
    for key, value in payload.items():
        if isinstance(value, (list, tuple, dict, set)):
            parts.append(f"{key}=[{len(value)}]")
        elif isinstance(value, float):
            parts.append(f"{key}={value:.2f}")
        else:
            parts.append(f"{key}={value}")
    text = ", ".join(parts)
    return text if len(text) <= limit else text[: limit - 3] + "..."


class Message:
    __slots__ = ("msg_id", "tick", "topic", "sender", "payload")

    def __init__(self, msg_id, tick, topic, sender, payload):
        self.msg_id = msg_id
        self.tick = tick
        self.topic = topic
        self.sender = sender
        self.payload = payload

    def to_dict(self):
        return {
            "id": self.msg_id,
            "tick": self.tick,
            "topic": self.topic,
            "sender": self.sender,
            "summary": _summarize(self.payload),
        }

    def __repr__(self):
        return f"<Message #{self.msg_id} t={self.tick} {self.topic} from {self.sender}>"


class MessageBus:
    """Publish/subscribe event bus + service registry shared by all agents."""

    def __init__(self, history_size=400):
        self._subscribers = defaultdict(list)
        self._services = {}
        self.history = deque(maxlen=history_size)
        self._ids = itertools.count(1)
        self.tick = 0
        self.topic_counts = defaultdict(int)
        self.service_calls = defaultdict(int)

    # ------------------------------------------------------------ events
    def subscribe(self, topic, handler):
        """Subscribe a handler to a topic. Use "*" to receive every message."""
        self._subscribers[topic].append(handler)

    def publish(self, topic, sender, payload=None):
        payload = payload or {}
        msg = Message(next(self._ids), self.tick, topic, sender, payload)
        self.history.append(msg)
        self.topic_counts[topic] += 1
        handlers = list(self._subscribers.get(topic, ())) + list(self._subscribers.get("*", ()))
        for handler in handlers:
            handler(msg)
        return msg

    # ---------------------------------------------------------- services
    def register_service(self, name, func):
        if name in self._services:
            raise ValueError(f"Service '{name}' is already registered")
        self._services[name] = func

    def has_service(self, name):
        return name in self._services

    def request(self, name, **kwargs):
        if name not in self._services:
            raise LookupError(f"No agent provides the service '{name}'")
        self.service_calls[name] += 1
        return self._services[name](**kwargs)

    # ------------------------------------------------------------- utils
    def recent(self, n=20, exclude_topics=()):
        out = [m.to_dict() for m in self.history if m.topic not in exclude_topics]
        return out[-n:]
