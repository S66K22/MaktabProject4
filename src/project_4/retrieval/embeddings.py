from langchain_core.embeddings import Embeddings


class RetrievalEmbeddings(Embeddings):
    def __init__(
        self, document_embeddings: Embeddings, query_embeddings: Embeddings
    ) -> None:
        if not isinstance(document_embeddings, Embeddings) or not isinstance(
            query_embeddings, Embeddings
        ):
            raise TypeError("Embeddings instances must be Embeddings type")
        self.document_embeddings = document_embeddings
        self.query_embeddings = query_embeddings

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not isinstance(texts, list):
            raise TypeError("texts must be list")
        if not all(isinstance(text, str) for text in texts):
            raise TypeError("each item of texts must be str")
        if len(texts) == 0:
            return []

        return self.document_embeddings.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        if not isinstance(text, str):
            raise TypeError("text must be str")
        return self.query_embeddings.embed_query(text)
