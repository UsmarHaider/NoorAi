"""
Base Agent and Message Bus for inter-agent communication.
"""

from dataclasses import dataclass, field
from typing import Any, Optional
from datetime import datetime
from enum import Enum


class AgentType(Enum):
    QUERY_ANALYZER = "query_analyzer"
    QURAN_SEARCH = "quran_search"
    HADITH_SEARCH = "hadith_search"
    WEB_SEARCH = "web_search"
    REFORMULATOR = "reformulator"
    EVALUATOR = "evaluator"
    SYNTHESIZER = "synthesizer"


@dataclass
class AgentMessage:
    """Message passed between agents."""
    sender: str
    content: str
    data: dict = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    target: Optional[str] = None  # Specific agent or None for broadcast

    def to_dict(self) -> dict:
        return {
            "sender": self.sender,
            "content": self.content,
            "data": self.data,
            "timestamp": self.timestamp,
            "target": self.target
        }


class MessageBus:
    """
    Shared message bus for agent communication.
    Agents post messages here and can read messages from other agents.
    """

    def __init__(self):
        self.messages: list[AgentMessage] = []
        self.context: dict = {}  # Shared context data

    def post(self, message: AgentMessage):
        """Post a message to the bus."""
        self.messages.append(message)

    def get_messages(self, agent_name: str = None) -> list[AgentMessage]:
        """Get all messages or messages for a specific agent."""
        if agent_name is None:
            return self.messages
        return [m for m in self.messages if m.target is None or m.target == agent_name]

    def get_messages_from(self, sender: str) -> list[AgentMessage]:
        """Get messages from a specific sender."""
        return [m for m in self.messages if m.sender == sender]

    def get_latest_from(self, sender: str) -> Optional[AgentMessage]:
        """Get the latest message from a specific sender."""
        msgs = self.get_messages_from(sender)
        return msgs[-1] if msgs else None

    def set_context(self, key: str, value: Any):
        """Set shared context data."""
        self.context[key] = value

    def get_context(self, key: str, default: Any = None) -> Any:
        """Get shared context data."""
        return self.context.get(key, default)

    def get_conversation_log(self) -> str:
        """Get formatted conversation log for synthesis."""
        log = []
        for msg in self.messages:
            log.append(f"🤖 {msg.sender}: {msg.content}")
        return "\n".join(log)

    def clear(self):
        """Clear all messages and context."""
        self.messages = []
        self.context = {}


class BaseAgent:
    """Base class for all agents."""

    name: str = "BaseAgent"
    description: str = "Base agent class"

    def __init__(self, message_bus: MessageBus):
        self.bus = message_bus

    def send_message(self, content: str, data: dict = None, target: str = None):
        """Send a message to the message bus."""
        msg = AgentMessage(
            sender=self.name,
            content=content,
            data=data or {},
            target=target
        )
        self.bus.post(msg)

    def read_messages(self) -> list[AgentMessage]:
        """Read messages addressed to this agent."""
        return self.bus.get_messages(self.name)

    def get_message_from(self, agent_name: str) -> Optional[AgentMessage]:
        """Get latest message from a specific agent."""
        return self.bus.get_latest_from(agent_name)

    async def execute(self, **kwargs) -> dict:
        """Execute the agent's task. Override in subclasses."""
        raise NotImplementedError("Subclasses must implement execute()")
