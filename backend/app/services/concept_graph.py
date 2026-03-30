"""
Dynamic Islamic Concepts Graph

Provides:
1. Topic expansion using related concepts
2. Graph-based navigation between Islamic concepts
3. Co-occurrence analysis for concept relationships
"""

from typing import Optional, Set
from dataclasses import dataclass, field
from collections import defaultdict
from app.core.logging import agent_logger as logger


@dataclass
class ConceptNode:
    """A concept in the Islamic knowledge graph."""
    name: str
    arabic: str
    urdu: str
    english: str
    category: str
    related: list[str] = field(default_factory=list)
    weight: float = 1.0


class IslamicConceptGraph:
    """
    Graph of Islamic concepts with relationships.

    Concepts are connected based on:
    1. Thematic similarity
    2. Quranic co-occurrence
    3. Hadith associations
    """

    def __init__(self):
        self.graph: dict[str, ConceptNode] = {}
        self.edges: dict[str, dict[str, float]] = defaultdict(dict)
        self._build_core_graph()

    def _build_core_graph(self):
        """Build the core concept graph with predefined relationships."""

        # Define categories and their concepts
        categories = {
            "ibadah": {
                "namaz": ConceptNode(
                    name="namaz", arabic="صلاۃ", urdu="نماز", english="prayer",
                    category="ibadah",
                    related=["wuzu", "qibla", "masjid", "jamaat", "imamat", "khushu", "tilawat"]
                ),
                "taraweeh": ConceptNode(
                    name="taraweeh", arabic="تراویح", urdu="تراویح", english="taraweeh prayer",
                    category="ibadah",
                    related=["ramadan", "qiyamulail", "tahajjud", "roza", "laylatul_qadr", "witr", "itikaaf"]
                ),
                "tahajjud": ConceptNode(
                    name="tahajjud", arabic="تہجد", urdu="تہجد", english="night prayer",
                    category="ibadah",
                    related=["qiyamulail", "taraweeh", "namaz", "witr", "nawafil"]
                ),
                "roza": ConceptNode(
                    name="roza", arabic="صوم", urdu="روزہ", english="fasting",
                    category="ibadah",
                    related=["ramadan", "sehri", "iftar", "taraweeh", "itikaaf", "zakat", "sadqa"]
                ),
                "zakat": ConceptNode(
                    name="zakat", arabic="زکوٰۃ", urdu="زکوٰۃ", english="charity",
                    category="ibadah",
                    related=["sadqa", "nisab", "maal", "faqeer", "miskeen", "ikhlas"]
                ),
                "hajj": ConceptNode(
                    name="hajj", arabic="حج", urdu="حج", english="pilgrimage",
                    category="ibadah",
                    related=["umrah", "kaaba", "tawaf", "sai", "mina", "arafat", "ihram"]
                ),
            },
            "aqeedah": {
                "tawheed": ConceptNode(
                    name="tawheed", arabic="توحید", urdu="توحید", english="monotheism",
                    category="aqeedah",
                    related=["iman", "shirk", "allah", "rububiyyah", "uluhiyyah", "asma_wa_sifat"]
                ),
                "iman": ConceptNode(
                    name="iman", arabic="ایمان", urdu="ایمان", english="faith",
                    category="aqeedah",
                    related=["tawheed", "risalat", "akhirat", "malaika", "kutub", "taqdeer"]
                ),
                "shirk": ConceptNode(
                    name="shirk", arabic="شرک", urdu="شرک", english="polytheism",
                    category="aqeedah",
                    related=["tawheed", "bidah", "kufr", "nifaq"]
                ),
            },
            "akhlaq": {
                "sabr": ConceptNode(
                    name="sabr", arabic="صبر", urdu="صبر", english="patience",
                    category="akhlaq",
                    related=["tawakkul", "shukr", "rida", "azmaish", "ibtila", "musibat"]
                ),
                "shukr": ConceptNode(
                    name="shukr", arabic="شکر", urdu="شکر", english="gratitude",
                    category="akhlaq",
                    related=["sabr", "naimat", "hamd", "rida"]
                ),
                "tawakkul": ConceptNode(
                    name="tawakkul", arabic="توکل", urdu="توکل", english="reliance on Allah",
                    category="akhlaq",
                    related=["sabr", "iman", "yaqeen", "khauf", "raja"]
                ),
                "taqwa": ConceptNode(
                    name="taqwa", arabic="تقویٰ", urdu="تقویٰ", english="god-consciousness",
                    category="akhlaq",
                    related=["iman", "khauf", "ihsan", "ikhlas", "muhasaba"]
                ),
                "ikhlas": ConceptNode(
                    name="ikhlas", arabic="اخلاص", urdu="اخلاص", english="sincerity",
                    category="akhlaq",
                    related=["niyyat", "riya", "taqwa", "ibadah"]
                ),
                "taubah": ConceptNode(
                    name="taubah", arabic="توبہ", urdu="توبہ", english="repentance",
                    category="akhlaq",
                    related=["istigfar", "gunah", "maghfirat", "rahmat", "nadamat"]
                ),
            },
            "entertainment": {
                "music": ConceptNode(
                    name="music", arabic="موسیقی", urdu="موسیقی", english="music",
                    category="entertainment",
                    related=["halal", "haram", "lahw", "gaana", "daff", "singing"]
                ),
                "gaana": ConceptNode(
                    name="gaana", arabic="غناء", urdu="گانا", english="singing",
                    category="entertainment",
                    related=["music", "halal", "haram", "lahw", "daff"]
                ),
            },
            "muamalat": {
                "halal": ConceptNode(
                    name="halal", arabic="حلال", urdu="حلال", english="permissible",
                    category="muamalat",
                    related=["haram", "makrooh", "mubah", "tijarat", "rizq"]
                ),
                "haram": ConceptNode(
                    name="haram", arabic="حرام", urdu="حرام", english="forbidden",
                    category="muamalat",
                    related=["halal", "gunah", "riba", "sharr"]
                ),
                "riba": ConceptNode(
                    name="riba", arabic="ربا", urdu="سود", english="interest/usury",
                    category="muamalat",
                    related=["haram", "tijarat", "maal", "zulm"]
                ),
                "nikah": ConceptNode(
                    name="nikah", arabic="نکاح", urdu="نکاح", english="marriage",
                    category="muamalat",
                    related=["talaq", "mahr", "walima", "purdah", "family"]
                ),
            },
            "akhirah": {
                "maut": ConceptNode(
                    name="maut", arabic="موت", urdu="موت", english="death",
                    category="akhirah",
                    related=["qabr", "barzakh", "qiyamat", "hisab"]
                ),
                "jannat": ConceptNode(
                    name="jannat", arabic="جنت", urdu="جنت", english="paradise",
                    category="akhirah",
                    related=["jaza", "naimat", "ridwan", "firdaus"]
                ),
                "jahannam": ConceptNode(
                    name="jahannam", arabic="جہنم", urdu="جہنم", english="hellfire",
                    category="akhirah",
                    related=["azaab", "gunah", "saza", "naar"]
                ),
                "qiyamat": ConceptNode(
                    name="qiyamat", arabic="قیامت", urdu="قیامت", english="day of judgment",
                    category="akhirah",
                    related=["hisab", "mizaan", "sirat", "shafaat"]
                ),
            },
        }

        # Build the graph
        for category, concepts in categories.items():
            for name, node in concepts.items():
                self.graph[name] = node
                # Create bidirectional edges
                for related in node.related:
                    self.edges[name][related] = 1.0
                    self.edges[related][name] = 1.0

    def add_concept(self, concept: ConceptNode):
        """Add a new concept to the graph."""
        self.graph[concept.name] = concept
        for related in concept.related:
            self.edges[concept.name][related] = 1.0
            self.edges[related][concept.name] = 1.0

    def get_related_concepts(
        self,
        concept: str,
        depth: int = 2,
        max_results: int = 10
    ) -> list[str]:
        """
        Get related concepts up to N hops away.

        Args:
            concept: Starting concept name
            depth: Maximum number of hops
            max_results: Maximum number of related concepts to return

        Returns:
            List of related concept names
        """
        concept_lower = concept.lower()
        related: Set[str] = set()
        visited: Set[str] = {concept_lower}
        queue = [(concept_lower, 0)]

        while queue and len(related) < max_results:
            current, level = queue.pop(0)

            if level > depth:
                continue

            # Check direct match
            if current in self.graph:
                for neighbor in self.graph[current].related:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        related.add(neighbor)
                        queue.append((neighbor, level + 1))

            # Check edge connections
            if current in self.edges:
                for neighbor in self.edges[current]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        related.add(neighbor)
                        queue.append((neighbor, level + 1))

        # Sort by relevance (closer concepts first) and limit
        return list(related)[:max_results]

    def expand_query_terms(
        self,
        topic: str,
        depth: int = 1,
        include_translations: bool = True
    ) -> list[str]:
        """
        Expand a topic into search terms using the concept graph.

        Args:
            topic: Topic to expand
            depth: Depth of expansion
            include_translations: Whether to include Arabic/Urdu terms

        Returns:
            List of expanded search terms
        """
        terms = [topic]
        topic_lower = topic.lower()

        # Get the concept node if exists
        if topic_lower in self.graph:
            node = self.graph[topic_lower]

            # Add translations
            if include_translations:
                if node.arabic:
                    terms.append(node.arabic)
                if node.urdu:
                    terms.append(node.urdu)
                if node.english:
                    terms.append(node.english)

        # Get related concepts
        related = self.get_related_concepts(topic_lower, depth)
        for rel in related:
            if rel in self.graph:
                rel_node = self.graph[rel]
                terms.append(rel_node.name)
                if include_translations:
                    if rel_node.arabic:
                        terms.append(rel_node.arabic)
                    if rel_node.urdu:
                        terms.append(rel_node.urdu)

        # Remove duplicates while preserving order
        seen = set()
        unique_terms = []
        for t in terms:
            if t.lower() not in seen:
                seen.add(t.lower())
                unique_terms.append(t)

        return unique_terms

    def get_concept_info(self, concept: str) -> Optional[dict]:
        """Get information about a concept."""
        concept_lower = concept.lower()
        if concept_lower in self.graph:
            node = self.graph[concept_lower]
            return {
                "name": node.name,
                "arabic": node.arabic,
                "urdu": node.urdu,
                "english": node.english,
                "category": node.category,
                "related": node.related,
            }
        return None

    def get_concepts_by_category(self, category: str) -> list[dict]:
        """Get all concepts in a category."""
        return [
            {
                "name": node.name,
                "arabic": node.arabic,
                "urdu": node.urdu,
                "english": node.english,
            }
            for node in self.graph.values()
            if node.category == category
        ]

    def find_path(self, start: str, end: str, max_depth: int = 5) -> Optional[list[str]]:
        """
        Find the shortest path between two concepts.

        Args:
            start: Starting concept
            end: Ending concept
            max_depth: Maximum path length

        Returns:
            List of concepts forming the path, or None if no path found
        """
        start_lower = start.lower()
        end_lower = end.lower()

        if start_lower not in self.graph or end_lower not in self.graph:
            return None

        # BFS for shortest path
        queue = [(start_lower, [start_lower])]
        visited = {start_lower}

        while queue:
            current, path = queue.pop(0)

            if len(path) > max_depth:
                continue

            if current == end_lower:
                return path

            # Get neighbors
            neighbors = set()
            if current in self.graph:
                neighbors.update(self.graph[current].related)
            if current in self.edges:
                neighbors.update(self.edges[current].keys())

            for neighbor in neighbors:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, path + [neighbor]))

        return None


# Singleton instance
concept_graph = IslamicConceptGraph()


def expand_topic(topic: str, depth: int = 1) -> list[str]:
    """
    Convenience function to expand a topic into related search terms.

    Args:
        topic: Topic to expand
        depth: Depth of expansion

    Returns:
        List of expanded terms
    """
    return concept_graph.expand_query_terms(topic, depth)


def get_related(concept: str, max_results: int = 8) -> list[str]:
    """
    Convenience function to get related concepts.

    Args:
        concept: Concept name
        max_results: Maximum results

    Returns:
        List of related concept names
    """
    return concept_graph.get_related_concepts(concept, depth=2, max_results=max_results)
