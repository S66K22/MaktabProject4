from qdrant_client import QdrantClient, models


def ensure_collection(client: QdrantClient, collection_name: str) -> None:
    if not isinstance(client, QdrantClient):
        raise TypeError("client must be QdrantClient")

    if not isinstance(collection_name, str):
        raise TypeError("collection_name must be str")
    if not collection_name.strip():
        raise ValueError(
            "collection_name must not be empty or filled with white spaces"
        )

    if not client.collection_exists(collection_name):
        client.create_collection(
            collection_name,
            vectors_config=models.VectorParams(
                size=1024, distance=models.Distance.COSINE
            ),
        )

    info = client.get_collection(collection_name)
    vector_config = info.config.params.vectors

    if not isinstance(vector_config, models.VectorParams):
        raise ValueError("Expected one unnamed vector configuration")

    if vector_config.size != 1024 or vector_config.distance != models.Distance.COSINE:
        raise ValueError(
            f"Collection {collection_name!r} must use "
            "1024 dimensions and cosine distance"
        )
