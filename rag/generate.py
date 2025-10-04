import json, re, requests
from typing import List, Dict, Tuple
import tiktoken
import pandas as pd

from rag.rerank import hybrid_retrieve_rerank  # your Phase 4 function

GEN_MODEL = "llama3.2:3b"
CTX_TOKEN_BUDGET = 1800  
ANS_TOKEN_BUDGET = 512   

def _enc():
    return tiktoken.get_encoding("cl100k_base")

def estimate_tokens(text: str) -> int:
    return len(_enc().encode(text))

def select_context(query: str, max_chunks: int = 8, ctx_budget_tokens: int = CTX_TOKEN_BUDGET) -> pd.DataFrame:
    df = hybrid_retrieve_rerank(query, topk=32)
    kept_rows = []
    used_tokens = 0
    for _, row in df.iterrows():
        chunk_text = row["text"]
        t = estimate_tokens(chunk_text)
        if t > ctx_budget_tokens * 0.6:
            chunk_text = chunk_text[:2000]  # char fallback; keeps code simple
            row = row.copy()
            row["text"] = chunk_text
            t = estimate_tokens(chunk_text)
        if used_tokens + t > ctx_budget_tokens:
            continue
        kept_rows.append(row)
        used_tokens += t
        if len(kept_rows) >= max_chunks:
            break
    return pd.DataFrame(kept_rows)

def build_citations(chunks_df: pd.DataFrame) -> Tuple[List[Dict], Dict[str, int]]:
    """
    Assign [n] numbers per URL in order of first appearance.
    Returns:
      sources_list: [{"n":1,"url":...,"title":...}, ...]
      url_to_n: {"https://...": 1, ...}
    """
    url_to_n, sources, seen = {}, [], set()
    n = 1
    for _, r in chunks_df.iterrows():
        url = (r.get("url") or "").strip()
        title = ""
        # Try to infer a title from the first line of the text
        first_line = r["text"].splitlines()[0].strip() if r["text"] else ""
        if first_line and len(first_line) < 120:
            title = first_line
        if url and url not in url_to_n:
            url_to_n[url] = n
            sources.append({"n": n, "url": url, "title": title})
            n += 1
    return sources, url_to_n

def render_context_block(chunks_df: pd.DataFrame, url_to_n: Dict[str, int]) -> str:
    """
    Context format that’s easy for the model to cite:
    [1] URL: ...
    Excerpt:
    ...
    ---
    """
    blocks = []
    for _, r in chunks_df.iterrows():
        url = (r.get("url") or "").strip()
        n = url_to_n.get(url, None)
        header = f"[{n}] URL: {url}" if n else f"[?] URL: {url}"
        text = r["text"].strip()
        blocks.append(f"{header}\nExcerpt:\n{text}\n---")
    return "\n".join(blocks)

SYSTEM_INSTRUCTIONS = (
    "You are a helpful assistant answering questions about Eluvio.\n"
    "If the answer is not clear, say you don’t know.\n"
    "Cite sources inline using bracketed numbers like [1], [2] that match the Context URLs.\n"
    "Be concise and accurate. Do not invent details."
)

def build_prompt(query: str, context_blocks: str) -> str:
    return (
        f"{SYSTEM_INSTRUCTIONS}\n\n"
        f"Context:\n{context_blocks}\n\n"
        f"Question: {query}\n"
        f"Answer (with citations):"
    )

def generate_with_ollama(prompt: str, max_tokens: int = ANS_TOKEN_BUDGET, temperature: float = 0.3) -> str:
    resp = requests.post(
        "http://localhost:11434/api/generate",
        json={
            "model": GEN_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                "top_p": 0.9,
                "repeat_penalty": 1.05
            }
        },
        timeout=120
    )
    resp.raise_for_status()
    return resp.json()["response"].strip()

CITATION_PATTERN = re.compile(r"\[(\d{1,2})\]")

def ensure_sources_footer(answer_text: str, sources: List[Dict]) -> str:
    """
    Append a 'Sources' footer that only lists sources actually cited in the answer.
    If the model forgets citations, fallback to showing all sources.
    """
    if not sources:
        return answer_text

    used_nums = {int(m.group(1)) for m in CITATION_PATTERN.finditer(answer_text)}
    filtered_sources = [s for s in sources if s["n"] in used_nums]
    if not filtered_sources:
        filtered_sources = sources

    # Build footer
    lines = ["", "Sources:"]
    for s in filtered_sources:
        if s.get("title"):
            lines.append(f"[{s['n']}] {s['title']} — {s['url']}")
        else:
            lines.append(f"[{s['n']}] {s['url']}")

    return answer_text.rstrip() + "\n" + "\n".join(lines)
def answer(query: str) -> Dict:
    chunks_df = select_context(query, max_chunks=8, ctx_budget_tokens=CTX_TOKEN_BUDGET)
    if chunks_df.empty:
        return {
            "response": "I’m not seeing enough information in the Eluvio corpus to answer that confidently.",
            "citations": []
        }

    sources, url_to_n = build_citations(chunks_df)
    context_blocks = render_context_block(chunks_df, url_to_n)
    prompt = build_prompt(query, context_blocks)
    raw_answer = generate_with_ollama(prompt, max_tokens=ANS_TOKEN_BUDGET, temperature=0.1)

    used_nums = {int(m.group(1)) for m in CITATION_PATTERN.finditer(raw_answer)}
    filtered_sources = [s for s in sources if s["n"] in used_nums] or sources

    remap = {}
    new_sources = []
    for i, s in enumerate(filtered_sources, start=1):
        remap[s["n"]] = i
        new_sources.append({"n": i, "url": s["url"], "title": s.get("title", "")})

    final_text = raw_answer
    for old, new in remap.items():
        final_text = final_text.replace(f"[{old}]", f"[{new}]")

    final_text = ensure_sources_footer(final_text, new_sources)

    citations = [{"n": s["n"], "url": s["url"]} for s in new_sources]

    return {
        "response": final_text,
        "citations": citations,
        "used_chunks": len(chunks_df)
    }
