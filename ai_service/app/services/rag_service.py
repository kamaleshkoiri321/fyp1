from loguru import logger
from app.services.embedding_service import EmbeddingService


class RAGService:
    def __init__(self):
        self.embedding_service = EmbeddingService()

    def retrieve_context(self, transcript: str, top_k: int = 5, distance_threshold: float = 1.5) -> str:
        logger.info("Retrieving RAG context for transcript")
        results = self.embedding_service.search(transcript, top_k=top_k, distance_threshold=distance_threshold)

        if not results:
            logger.warning("No RAG results found")
            return ""

        context_parts = []
        for i, result in enumerate(results, 1):
            source = result["source"].replace(".txt", "").replace("_", " ").title()
            context_parts.append(f"[{source}] {result['text']}")

        context = "\n\n".join(context_parts)
        logger.info(f"Retrieved {len(results)} context chunks from RAG")
        return context
