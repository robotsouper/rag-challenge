import os, json
import tiktoken  # or nltk

CHUNK_SIZE = 400   # tokens
CHUNK_OVERLAP = 50

def tokenize(text):
    enc = tiktoken.get_encoding("cl100k_base")
    return enc.encode(text)

def chunk_text(text, url):
    tokens = tokenize(text)
    chunks = []
    for i in range(0, len(tokens), CHUNK_SIZE - CHUNK_OVERLAP):
        window = tokens[i:i+CHUNK_SIZE]
        chunk_text = tiktoken.get_encoding("cl100k_base").decode(window)
        chunks.append({"url": url, "text": chunk_text, "start": i, "end": i+len(window)})
    return chunks

def build_chunks(clean_dir="data/clean", out_file="data/chunks.jsonl"):
    with open(out_file, "w", encoding="utf-8") as fout:
        for fname in os.listdir(clean_dir):
            if not fname.endswith(".txt"): continue
            url, _, text = open(os.path.join(clean_dir, fname), encoding="utf-8").read().partition("\n\n")
            for chunk in chunk_text(text, url.strip()):
                fout.write(json.dumps(chunk, ensure_ascii=False) + "\n")

if __name__ == "__main__":
    build_chunks()
