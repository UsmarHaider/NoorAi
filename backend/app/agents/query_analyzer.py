"""
Query Analyzer Agent - Understands user intent and extracts search terms.
"""

from openai import OpenAI
from app.agents.base import BaseAgent, MessageBus
from app.core.config import get_settings


class QueryAnalyzerAgent(BaseAgent):
    """
    Analyzes user query to:
    - Understand intent (Quran, Hadith, or both)
    - Extract keywords in multiple languages
    - Convert Roman Urdu to searchable terms
    """

    name = "QueryAnalyzer"
    description = "Analyzes user queries and extracts search intent"

    def __init__(self, message_bus: MessageBus):
        super().__init__(message_bus)
        settings = get_settings()
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.model

    async def execute(self, query: str) -> dict:
        """Analyze the query and extract intent."""

        prompt = f"""Analyze this Islamic question and extract search information.

Question: {query}

Return a JSON object with:
1. "intent": What the user wants to know (brief)
2. "sources": List of sources to search ["quran", "hadith", "both"]
3. "keywords_roman": Keywords in Roman Urdu
4. "keywords_urdu": Keywords in Urdu script
5. "keywords_arabic": Keywords in Arabic (if applicable)
6. "keywords_english": Keywords in English
7. "topic": Main topic (namaz, roza, zakat, hajj, iman, etc.)
8. "needs_web_search": true/false - if scholarly context would help

Example output:
{{
    "intent": "User wants to know importance of prayer",
    "sources": ["quran", "hadith"],
    "keywords_roman": ["namaz", "salah", "ahmiyat", "farz"],
    "keywords_urdu": ["نماز", "صلاۃ", "اہمیت", "فرض"],
    "keywords_arabic": ["صلاة", "فرض"],
    "keywords_english": ["prayer", "salah", "importance", "obligatory"],
    "topic": "namaz",
    "needs_web_search": false
}}

Return ONLY valid JSON, no explanation."""

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            response_format={"type": "json_object"}
        )

        import json
        result = json.loads(response.choices[0].message.content)

        # Store in context
        self.bus.set_context("query_analysis", result)
        self.bus.set_context("original_query", query)

        # Send message to other agents
        self.send_message(
            content=f"Query analyzed: {result['intent']}. Topic: {result['topic']}. Sources: {result['sources']}",
            data=result
        )

        return result
