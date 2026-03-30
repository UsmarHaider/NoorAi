"""
Conversation Memory Service

Provides:
1. Multi-turn conversation context
2. Pronoun resolution (it -> previous topic)
3. Topic tracking across turns
4. Follow-up question support
"""

import re
from datetime import datetime
from typing import Optional
from dataclasses import dataclass, field
from collections import deque
from app.core.logging import agent_logger as logger


@dataclass
class ConversationTurn:
    """Single turn in a conversation."""
    query: str
    response: str
    sources: list
    topics: list[str]
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: dict = field(default_factory=dict)


class ConversationMemory:
    """
    Manages conversation history and context for follow-up questions.
    """

    def __init__(self, max_history: int = 10):
        """
        Initialize conversation memory.

        Args:
            max_history: Maximum number of turns to remember
        """
        self.max_history = max_history
        self.history: deque[ConversationTurn] = deque(maxlen=max_history)
        self.context = {
            "last_topic": None,
            "last_entity": None,
            "mentioned_verses": [],
            "mentioned_hadiths": [],
            "mentioned_scholars": [],
            "current_discussion": None,
        }

    def add_turn(
        self,
        query: str,
        response: str,
        sources: list,
        topics: Optional[list[str]] = None,
        metadata: Optional[dict] = None
    ):
        """
        Add a conversation turn to memory.

        Args:
            query: User's query
            response: System's response
            sources: Sources used in response
            topics: Topics discussed
            metadata: Additional metadata
        """
        turn = ConversationTurn(
            query=query,
            response=response,
            sources=sources,
            topics=topics or [],
            metadata=metadata or {}
        )
        self.history.append(turn)
        self._update_context(turn)

        logger.debug(f"Added turn to memory. Total turns: {len(self.history)}")

    def _update_context(self, turn: ConversationTurn):
        """Update context based on new turn."""
        # Update last topic
        if turn.topics:
            self.context["last_topic"] = turn.topics[0]

        # Extract mentioned entities from sources
        for source in turn.sources:
            source_type = source.get("type", "")
            if source_type == "quran":
                verse_ref = source.get("reference", "")
                if verse_ref and verse_ref not in self.context["mentioned_verses"]:
                    self.context["mentioned_verses"].append(verse_ref)
            elif source_type == "hadith":
                hadith_ref = source.get("reference", "")
                if hadith_ref and hadith_ref not in self.context["mentioned_hadiths"]:
                    self.context["mentioned_hadiths"].append(hadith_ref)
            elif source_type == "tafseer":
                scholar = source.get("reference", "").split(" - ")[0] if source.get("reference") else ""
                if scholar and scholar not in self.context["mentioned_scholars"]:
                    self.context["mentioned_scholars"].append(scholar)

        # Keep only recent mentions
        self.context["mentioned_verses"] = self.context["mentioned_verses"][-10:]
        self.context["mentioned_hadiths"] = self.context["mentioned_hadiths"][-10:]
        self.context["mentioned_scholars"] = self.context["mentioned_scholars"][-5:]

    def resolve_pronouns(self, query: str) -> str:
        """
        Resolve pronouns in query using conversation context.

        Args:
            query: User's query with potential pronouns

        Returns:
            Query with pronouns resolved
        """
        if not self.context["last_topic"]:
            return query

        query_lower = query.lower()
        resolved = query

        # Pronoun patterns to resolve
        pronoun_patterns = [
            (r'\b(is it|yeh kya|ye kya)\b', f"is {self.context['last_topic']}"),
            (r'\b(about it|iske baare mein|is ke baare)\b', f"about {self.context['last_topic']}"),
            (r'\b(its|iski|iska)\b', f"{self.context['last_topic']}'s"),
            (r'^(aur|and)\s', f"more about {self.context['last_topic']} "),
            (r'\b(what else|aur kya)\b', f"what else about {self.context['last_topic']}"),
            (r'\b(more details|mazeed)\b', f"more details about {self.context['last_topic']}"),
        ]

        for pattern, replacement in pronoun_patterns:
            if re.search(pattern, query_lower):
                resolved = re.sub(pattern, replacement, resolved, flags=re.IGNORECASE)
                logger.debug(f"Resolved pronoun: '{query}' -> '{resolved}'")
                break

        return resolved

    def get_context_prompt(self) -> str:
        """
        Generate context prompt from conversation history.

        Returns:
            Context string for LLM prompt
        """
        if not self.history:
            return ""

        context_parts = ["Previous conversation context:"]

        # Include last 3 turns summary
        recent_turns = list(self.history)[-3:]
        for i, turn in enumerate(recent_turns, 1):
            topics_str = ", ".join(turn.topics[:3]) if turn.topics else "general"
            context_parts.append(f"  Turn {i}: Asked about {topics_str}")

        # Include active context
        if self.context["last_topic"]:
            context_parts.append(f"\nCurrent topic: {self.context['last_topic']}")

        if self.context["mentioned_verses"]:
            context_parts.append(f"Referenced verses: {', '.join(self.context['mentioned_verses'][-5:])}")

        if self.context["mentioned_hadiths"]:
            context_parts.append(f"Referenced hadiths: {', '.join(self.context['mentioned_hadiths'][-3:])}")

        return "\n".join(context_parts)

    def is_follow_up(self, query: str) -> bool:
        """
        Determine if query is a follow-up question.

        Args:
            query: User's query

        Returns:
            True if query appears to be a follow-up
        """
        if not self.history:
            return False

        query_lower = query.lower()

        # Follow-up indicators
        follow_up_patterns = [
            r'^(and|aur|or)\s',
            r'\b(it|this|that|yeh|wo|is|us)\b',
            r'^(what about|how about|kya)',
            r'\b(more|mazeed|aur bataein)\b',
            r'^(why|kyun|kaise)\b',
            r'\b(also|bhi)\b',
            r'^(explain|samjhao|batao)\s',
        ]

        for pattern in follow_up_patterns:
            if re.search(pattern, query_lower):
                return True

        # Short queries after conversation are likely follow-ups
        if len(query.split()) <= 4 and len(self.history) > 0:
            return True

        return False

    def get_related_queries(self) -> list[str]:
        """
        Generate suggested follow-up queries based on context.

        Returns:
            List of suggested follow-up questions
        """
        suggestions = []

        if self.context["last_topic"]:
            topic = self.context["last_topic"]
            suggestions.extend([
                f"Quran mein {topic} ke baare mein aur batao",
                f"{topic} ki hadith mein wazahat",
                f"Scholars {topic} ke baare mein kya kehte hain",
            ])

        if self.context["mentioned_verses"]:
            last_verse = self.context["mentioned_verses"][-1]
            suggestions.append(f"{last_verse} ki tafseer")

        return suggestions[:4]

    def clear(self):
        """Clear conversation history and context."""
        self.history.clear()
        self.context = {
            "last_topic": None,
            "last_entity": None,
            "mentioned_verses": [],
            "mentioned_hadiths": [],
            "mentioned_scholars": [],
            "current_discussion": None,
        }
        logger.debug("Conversation memory cleared")

    def to_dict(self) -> dict:
        """Convert memory to dictionary for serialization."""
        return {
            "history": [
                {
                    "query": t.query,
                    "response": t.response[:500],  # Truncate for storage
                    "sources": t.sources,
                    "topics": t.topics,
                    "timestamp": t.timestamp.isoformat(),
                }
                for t in self.history
            ],
            "context": self.context,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ConversationMemory":
        """Create memory instance from dictionary."""
        memory = cls()
        memory.context = data.get("context", memory.context)

        for turn_data in data.get("history", []):
            turn = ConversationTurn(
                query=turn_data["query"],
                response=turn_data["response"],
                sources=turn_data["sources"],
                topics=turn_data["topics"],
                timestamp=datetime.fromisoformat(turn_data["timestamp"]),
            )
            memory.history.append(turn)

        return memory


class ConversationManager:
    """
    Manages multiple conversation sessions.
    """

    def __init__(self):
        self.sessions: dict[str, ConversationMemory] = {}

    def get_or_create_session(self, session_id: str) -> ConversationMemory:
        """Get existing session or create new one."""
        if session_id not in self.sessions:
            self.sessions[session_id] = ConversationMemory()
            logger.debug(f"Created new conversation session: {session_id}")
        return self.sessions[session_id]

    def delete_session(self, session_id: str):
        """Delete a conversation session."""
        if session_id in self.sessions:
            del self.sessions[session_id]
            logger.debug(f"Deleted conversation session: {session_id}")

    def cleanup_old_sessions(self, max_age_hours: int = 24):
        """Remove sessions older than max_age_hours."""
        now = datetime.now()
        to_delete = []

        for session_id, memory in self.sessions.items():
            if memory.history:
                last_turn = memory.history[-1]
                age = (now - last_turn.timestamp).total_seconds() / 3600
                if age > max_age_hours:
                    to_delete.append(session_id)

        for session_id in to_delete:
            del self.sessions[session_id]

        if to_delete:
            logger.info(f"Cleaned up {len(to_delete)} old conversation sessions")


# Global conversation manager
conversation_manager = ConversationManager()


def get_conversation_memory(session_id: str) -> ConversationMemory:
    """
    Get conversation memory for a session.

    Args:
        session_id: Unique session identifier

    Returns:
        ConversationMemory instance
    """
    return conversation_manager.get_or_create_session(session_id)
