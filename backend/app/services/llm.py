from openai import OpenAI
from app.core.config import get_settings
from app.core.prompts import SYSTEM_PROMPT, NO_CONTEXT_RESPONSE


class LLMService:
    def __init__(self):
        settings = get_settings()
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.model

    def generate_response(self, query: str, context_docs: list[dict]) -> str:
        """
        Generate a response using the LLM with retrieved context.

        Args:
            query: User's question
            context_docs: Retrieved documents from vector search

        Returns:
            Generated response string
        """
        if not context_docs:
            return NO_CONTEXT_RESPONSE

        # Build context from retrieved documents
        context_parts = []
        for i, doc in enumerate(context_docs, 1):
            meta = doc.get("metadata", {})
            context_part = f"""
--- Document {i} ---
Source: {meta.get('source', 'Unknown')}
Surah: {meta.get('surah_name', '')} ({meta.get('surah_number', '')})
Ayah: {meta.get('ayah_number', '')}
Arabic: {meta.get('arabic_text', '')}
Urdu Translation: {meta.get('urdu_translation', '')}
Tafseer: {meta.get('tafseer', '')}
Text: {meta.get('text', '')}
"""
            context_parts.append(context_part)

        context_text = "\n".join(context_parts)

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"""## Retrieved Context (Qur'an/Hadith references):
{context_text}

## User's Question (Roman Urdu mein):
{query}

Context ko dhyan se parhein aur user ke sawal se match karein. Agar koi bhi relevant content mila, us se jawab banayein Roman Urdu mein. References zaroor include karein."""
            }
        ]

        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.3,
            max_tokens=1500
        )

        return response.choices[0].message.content


llm_service = LLMService()
