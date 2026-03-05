"""
Retrieval: embed the query with Voyage and run vector (ANN) search on Turbopuffer.

Flow:
  1. Embed the query text with voyage-3 (1024 dims, same as index).
  2. Query Turbopuffer namespace with rank_by=(vector, ANN, embedding).
  3. Return result rows with attributes (id, rerankSummary, deg_*, exp_*, etc.).
"""

import turbopuffer
import voyageai

from utils import TOP_K, get_env


# Turbopuffer and index settings (must match the indexed collection)
TPUF_REGION = "aws-us-west-2"
TPUF_NAMESPACE = "search-test-v4"
VOYAGE_MODEL = "voyage-3"


def retrieve_top_k(query_text: str, top_k: int = TOP_K):
    """
    Retrieve top-k candidate profiles from Turbopuffer for the given query.

    Args:
        query_text: Natural-language search query (e.g. config description).
        top_k: Number of candidates to return (default from utils.TOP_K; often overridden
               with RETRIEVE_TOP_K so we can rerank and then take top 10).

    Returns:
        List of result rows (Row or dict-like) with id, rerankSummary, deg_*, exp_*, etc.
    """
    # API keys from env (.env loaded in utils)
    tpuf_key = get_env("TURBOPUFFER_API_KEY")
    voyage_key = get_env("VOYAGE_API_KEY")

    # Embed query with same model used to build the index (voyage-3, 1024 dims)
    client = voyageai.Client(api_key=voyage_key)
    response = client.embed(query_text, model=VOYAGE_MODEL)
    embeddings = response.embeddings[0]

    # Vector search: ANN on the "vector" attribute, return full attributes
    tpuf = turbopuffer.Turbopuffer(api_key=tpuf_key, region=TPUF_REGION)
    ns = tpuf.namespace(TPUF_NAMESPACE)
    result = ns.query(
        rank_by=("vector", "ANN", embeddings),
        top_k=top_k,
        include_attributes=True,
    )
    return result.rows
