import numpy as np
import faiss, pickle, requests, re, json, pandas as pd

INDEX_DIR = "index"
EMBED_MODEL = "nomic-embed-text"
GEN_MODEL   = "llama3.2:3b"

def embed_query(query: str):
    r = requests.post("http://localhost:11434/api/embeddings",
                      json={"model": EMBED_MODEL, "prompt": query}, timeout=60)
    r.raise_for_status()
    return np.array(r.json()["embedding"], dtype="float32")

def normalize(vecs):
    norms = np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-12
    return vecs / norms

def tokenize(s):
    return re.findall(r"[A-Za-z0-9]+", s.lower())

def retrieve(query, k_vec=20, k_bm25=20):
    # Load indices
    faiss_index = faiss.read_index(f"{INDEX_DIR}/faiss.index")
    meta = pd.read_parquet(f"{INDEX_DIR}/meta.parquet")
    with open(f"{INDEX_DIR}/bm25.pkl", "rb") as f:
        bm25 = pickle.load(f)

    # FAISS search
    qv = embed_query(query).reshape(1, -1)
    qv = normalize(qv)
    D, I = faiss_index.search(qv, k_vec)
    vec_hits = [(int(i), float(d), "faiss") for i, d in zip(I[0], D[0])]

    # BM25 search
    toks = tokenize(query)
    scores = bm25.get_scores(toks)
    bm_idx = np.argsort(scores)[::-1][:k_bm25]
    bm_hits = [(int(i), float(scores[i]), "bm25") for i in bm_idx]

    return meta, vec_hits, bm_hits

def reciprocal_rank_fusion(results, k=60):
    """Fuse lists of (id, score, source)."""
    ranks = {}
    for source, hits in results.items():
        for rank, (id_, score, _) in enumerate(hits, start=1):
            ranks.setdefault(id_, 0.0)
            ranks[id_] += 1.0 / (k + rank)
    # sort descending
    fused = sorted(ranks.items(), key=lambda x: x[1], reverse=True)
    return fused

def rerank_with_llm(query, candidates, meta, topk=2):
    """Ask LLM to pick best chunks by relevance."""
    prompt = "You are ranking text chunks by how well they answer the question.\n"
    prompt += f"Question: {query}\n\n"
    for idx, (cid, score) in enumerate(candidates, 1):
        chunk = meta.iloc[cid]['text']
        prompt += f"[{idx}] (id={cid})\n{chunk}\n\n"
    prompt += "Rank the chunks from most to least relevant. Return only a JSON list of ids (e.g., [12,5,7,...])."

    r = requests.post("http://localhost:11434/api/generate",
                      json={"model": GEN_MODEL, "prompt": prompt, "stream": False}, timeout=120)
    r.raise_for_status()
    out = r.json()["response"]
    try:
        ranked = json.loads(out)
    except Exception:
        ranked = [cid for cid, _ in candidates]  # fallback
    return ranked[:topk]

def hybrid_retrieve_rerank(query, topk=8):
    meta, vec_hits, bm_hits = retrieve(query)
    fused = reciprocal_rank_fusion({"faiss": vec_hits, "bm25": bm_hits})
    # take top ~30 for re-rank
    top_candidates = fused[:30]
    ranked_ids = rerank_with_llm(query, top_candidates, meta, topk=topk)
    return meta.iloc[ranked_ids]
