import json, pickle, numpy as np, pandas as pd, faiss, requests, re

INDEX_DIR = "index"
EMBED_MODEL = "nomic-embed-text"

def embed(text):
    r = requests.post("http://localhost:11434/api/embeddings",
                      json={"model": EMBED_MODEL, "prompt": text}, timeout=60)
    r.raise_for_status()
    return np.array(r.json()["embedding"], dtype="float32")

def l2_normalize(M):
    norms = np.linalg.norm(M, axis=1, keepdims=True) + 1e-12
    return M / norms

def tokenize(s):
    return re.findall(r"[A-Za-z0-9]+", s.lower())

# Load FAISS + meta
faiss_index = faiss.read_index(f"{INDEX_DIR}/faiss.index")
meta = pd.read_parquet(f"{INDEX_DIR}/meta.parquet")
with open(f"{INDEX_DIR}/bm25.pkl", "rb") as f:
    bm25 = pickle.load(f)

def search(query, k=5):
    # vector search
    qv = embed(query).reshape(1, -1)
    qv = l2_normalize(qv)
    D, I = faiss_index.search(qv, k)
    vec_hits = [(int(i), float(d)) for i, d in zip(I[0], D[0])]

    # bm25 search
    toks = tokenize(query)
    scores = bm25.get_scores(toks)
    bm_idx = np.argsort(scores)[::-1][:k]
    lex_hits = [(int(i), float(scores[i])) for i in bm_idx]

    # simple merge (round-robin or score normalize)
    # here, just print both lists
    print("\nVector hits:")
    for i, s in vec_hits:
        print(f"- {s: .3f} | {meta.iloc[i]['url']} | {meta.iloc[i]['text'][:120]}...")

    print("\nBM25 hits:")
    for i, s in lex_hits:
        print(f"- {s: .3f} | {meta.iloc[i]['url']} | {meta.iloc[i]['text'][:120]}...")

if __name__ == "__main__":
    search("What is the Eluvio Content Fabric?")
