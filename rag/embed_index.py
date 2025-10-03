import os, json, math, time, pickle, re
from pathlib import Path
import requests
import numpy as np
import pandas as pd
import faiss
from rank_bm25 import BM25Okapi
from tqdm import tqdm


CHUNKS_FILE = "data/chunks.jsonl"   
INDEX_DIR   = "index"
EMBED_MODEL = "nomic-embed-text"
MAX_EMBED_CHARS = 8000 


os.makedirs(INDEX_DIR, exist_ok=True)

def embed_ollama(text: str):
    """Call Ollama embeddings HTTP API."""
    r = requests.post(
        "http://localhost:11434/api/embeddings",
        json={"model": EMBED_MODEL, "prompt": text},
        timeout=60
    )
    r.raise_for_status()
    data = r.json()
    return np.array(data["embedding"], dtype="float32")

def l2_normalize(M: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(M, axis=1, keepdims=True) + 1e-12
    return M / norms

def tokenize_for_bm25(s: str):
    return re.findall(r"[A-Za-z0-9]+", s.lower())

def load_chunks(path: str):
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            yield json.loads(line)

def main():
    metas = []
    vectors = []
    bm25_docs = []

    print(f"Reading chunks from {CHUNKS_FILE} ...")
    chunks_iter = list(load_chunks(CHUNKS_FILE))

    for rec in tqdm(chunks_iter, desc="Embedding chunks"):
        text = rec["text"][:MAX_EMBED_CHARS] 
        vec  = embed_ollama(text)
        vectors.append(vec)
        metas.append({
            "url": rec.get("url", ""),
            "start": rec.get("start", None),
            "end": rec.get("end", None),
            "text": rec["text"]
        })
        bm25_docs.append(tokenize_for_bm25(rec["text"]))

    X = np.vstack(vectors)
    D = X.shape[1]
    print(f"Embedded {X.shape[0]} chunks; dim={D}")

    # 2) Build FAISS cosine-sim index (normalize + inner product)
    Xn = l2_normalize(X)
    faiss_index = faiss.IndexFlatIP(D)
    faiss_index.add(Xn)
    faiss.write_index(faiss_index, os.path.join(INDEX_DIR, "faiss.index"))

    # 3) Persist raw embeddings (optional but handy)
    np.save(os.path.join(INDEX_DIR, "embeddings.npy"), X)

    # 4) Save metadata
    pd.DataFrame(metas).to_parquet(os.path.join(INDEX_DIR, "meta.parquet"))

    # 5) Build BM25 lexical index
    bm25 = BM25Okapi(bm25_docs)
    with open(os.path.join(INDEX_DIR, "bm25.pkl"), "wb") as f:
        pickle.dump(bm25, f)

    # 6) Save a tiny id→url map for quick lookups
    idmap = [{"id": i, "url": m["url"], "start": m["start"], "end": m["end"]} for i, m in enumerate(metas)]
    with open(os.path.join(INDEX_DIR, "idmap.json"), "w", encoding="utf-8") as f:
        json.dump(idmap, f, ensure_ascii=False, indent=2)

    print("Done. Files written under ./index/")
    print(" - faiss.index (vector search)")
    print(" - embeddings.npy (raw vectors)")
    print(" - meta.parquet (chunk metadata incl. text)")
    print(" - bm25.pkl (lexical search)")
    print(" - idmap.json (quick mapping)")

if __name__ == "__main__":
    main()
