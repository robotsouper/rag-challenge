# 🧩 Eluvio RAG Challenge — Project Report

## 📜 Steps Overview

1. **Read instructions and documents** — reviewed challenge email, GitHub starter repository, and Hugging Face RAG examples.  
2. **Planned** the architecture and data processing workflow.  
3. **Checked `https://eluv.io/robots.txt`** to ensure all scraping activities were authorized before beginning.  
4. **Scraping:** discovered that `<div id="app">` indicates a JavaScript-based Single Page Application (SPA).  
   → Used **Playwright** to render the full DOM and **BeautifulSoup** to parse and extract text and images.  
5. **Logging:** recorded every scraping operation. Logs are stored under `data/logs/` (excluded via `.gitignore` for best practice).  
6. **Data cleaning:**  
   - Extracted ~200 text files.  
   - Removed duplicates (same content with different URL endings).  
   - **OCRed 46 presentation slides** from [Eluvio Case Study — EPCR TV](https://eluv.io/case-studies/epcr-tv).  
   - Manually reviewed ~130 `.txt` files to remove low-information content.  
   - Final dataset: **94 high-quality text files**, plus 3 manually crafted documents (LinkedIn info, OCR summaries, and GPT-generated complements).  
7. **Chunking & Indexing:**  
   - Created `data/chunks.jsonl` (chunk size = 400 tokens, overlap = 50).  
   - Built hybrid indexes (FAISS + BM25), fused results (20 + 20 → 30 → 8), and reranked using **LLaMA 3.2 3B**.  
   - ✅ During scraping, preserved each chunk’s source URL, enabling automatic citation generation.  
8. **Prompt design:** constructed prompts so the model outputs **answers with citations**, reducing hallucination. Increased answer token limit to 512 for more complete responses.  
9. **Implemented Flask backend** (`server.py`) and tested `/ask`, `/ask_llm`, and `/health` endpoints.  
10. **Evaluation dataset:** created 39 questions — 15 easy (fill-in-the-blank), 14 hard (multi-file semantic retrieval), 10 GPT-generated — each with a reference answer.  
11. **Automated testing:** developed scripts that:  
    - Feed questions → retrieve answers → grade answers (1 to 5).  
    - Used a secondary API endpoint for grading.  
    - Determined **top K = 8** yields best balance (avg score ≈ 4.5, ~8 s latency on RTX 4070 Laptop GPU).  
    - Results stored in `./test/highlight_responses/` (`Question, Answer, My Answer, Grade` CSV format).  
12. **Documentation:** organized notes, wrote this `README.md`, and added API documentation under `docs/api_docs/API_DOCUMENTATION.md`.  

---

## 📂 Important Files

| File | Description |
|------|--------------|
| **`rag/scrape.py`** | Uses **Playwright** to render JavaScript pages and **BeautifulSoup** to extract text + images. Saves one `.txt` per URL to `data/raw/` and `data/clean/`. |
| **`rag/chunk.py`** | Segments text into overlapping chunks (400 tokens, 50 overlap) via `tiktoken`. Output: `data/chunks.jsonl`. |
| **`rag/embed_index.py`** | Converts chunks into a **hybrid FAISS + BM25 index**. Generates embeddings with Ollama’s `nomic-embed-text`, normalizes vectors, and stores `faiss.index`, `embeddings.npy`, `meta.parquet`, `bm25.pkl`, `idmap.json` under `index/`. |
| **`rag/rerank.py`** | Performs **LLM-based reranking** using **LLaMA 3.2:3B**. Prompts the model with `"You are ranking text chunks by how well they answer the question."` and reorders the top 30 retrieved candidates to select the 8 most relevant. |
| **`rag/generate.py`** | Backend logic for `/ask` endpoint. Builds final prompt with system context + top chunks, queries the model, and returns answer + citations to Flask. |

---

## 🚧 Obstacles and Possible Improvements

1. **PDF inclusion:** Found 10 PDFs during scraping. Future work: OCR and index them for a richer knowledge base.  
2. **Model compatibility:** Initial download of `llama3.2:3b` failed (“model corrupted”) due to an outdated Ollama version. Checked relevant issue post. Resolved after updating Ollama.  
3. **Grading inconsistency:**  
   - Example question: *“What does Eluvio reduce in media pipelines by avoiding duplication?”*  
   - Correct answer: “Copies.”  
   - Generated answer: "Eluvio reduces duplication in media pipelines by avoiding the creation of file copies, as stated on their website [2]. This is achieved through their Content Fabric platform, which delivers content directly from source as on-demand streams, live streams, and dynamic sequences without creating separate transcoding services, content delivery networks (CDNs), or aggregation services. This approach eliminates the need for duplication, resulting in reduced storage and bandwidth costs compared to legacy cloud/CDN systems [1]./n/n Sources:/n
[1] Eluvio is the creator of the “Content Fabric,” a decentralized, protocol‑level content distribution and storage system. — URL: http://eluv.io
[2] Eluvio is transforming the management, distribution, and economics of premium video for content owners. — URL: https://www.linkedin.com/company/eluv-io/about/"/n
   - Generated answer was fully correct but scored 4/5 when model was forced to output numbers only, yet scored 5/5 when reasoning was enabled.  
   - Hypothesis: even a small 3B model uses an internal “reasoning head” for grading; allowing structured rationales and then extracting the score could improve stability.  
4. **Hyperparameter exploration:** Tested `temperature = 0.3` (RAG) and `0.01` (grading). Differences minor; top-K and rerank have larger impact.  
5. **Evaluation depth:** Future iterations should expand the test set or use longer, human-verified reference answers for fairer grading.  

---

## ⚙️ How to Use

Since the index is already built (`./index/`), you can run the agent immediately.  

### 1️⃣ Install dependencies
```
pip install -r requirements.txt
```
> Tested with Python 3.9.13 (use version ≥ 3.9)

---

### 2️⃣ Verify Ollama and model
Check if Ollama and the model are available:
```
ollama list
```
If `llama3.2:3b` is missing, pull it:
```
ollama pull llama3.2:3b
```

---

### 3️⃣ Start the server
```
python server.py
```
This launches the API at:
```
http://127.0.0.1:5000
```

---

### 4️⃣ Send a query
```
curl -X POST http://127.0.0.1:5000/ask      -H "Content-Type: application/json"      -d '{"prompt": "What anti-piracy feature is embedded in the Eluvio Fabric?"}'
```

**Expected Output**
```
{
  "response": "The Eluvio Fabric uses forensic watermarking as its anti-piracy feature.",
  "citations": ["https://eluv.io/"],
  "latency_ms": 7234
}
```

---

### 5️⃣ Test the LLM directly (optional)
You can query the base model without retrieval:
```
curl -X POST http://127.0.0.1:5000/ask_llm      -H "Content-Type: application/json"      -d '{"prompt": "Summarize Eluvio in one sentence."}'
```

---

### 6️⃣ Check API health
```
curl http://127.0.0.1:5000/health
```
**Expected Output**
```
{
  "status": "ok",
  "ollama": true
}
```

---

## 🧩 API Reference

Full API documentation for `/ask`, `/ask_llm`, and `/health` is available in:  
📄 [`docs/api_doc.md`](docs/api_doc.md)

---

## 🧠 Notes

- All retrieved text data are **publicly accessible** from Eluvio’s website.  
- Web scraping followed ethical and legal standards (`robots.txt` verified).  
- The RAG pipeline is designed for **context-grounded, citation-supported** answers.  
- Average query latency: ~8 seconds on RTX 4070 Laptop GPU (8 GB VRAM).  
- The `/ask_llm` endpoint uses `temperature = 0.01` for deterministic grading; `/ask` uses `temperature = 0.3` for more natural answers.  

---

## ❤️ Acknowledgment

Special thanks to **ChatGPT** for technical assistance and debugging support throughout the project.

---

**Author:** Jim Fan  
**Date:** October 2025  
**Contact:** [GitHub: robotsouper](https://github.com/robotsouper)
