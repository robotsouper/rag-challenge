from rag import answer, hybrid_retrieve_rerank

if __name__ == "__main__":
    q = "What is the Eluvio Content Fabric and how is it different from traditional CDNs?"
    out = answer(q)
    print("\n=== RESPONSE ===\n")
    print(out["response"])
    print("\n=== CITATIONS ===\n")
    print(out["citations"])
