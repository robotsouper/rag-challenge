# 🧠 API Documentation

This API powers the Eluvio RAG question-answering agent.  
It exposes endpoints for full retrieval-augmented answering, direct LLM access, and health checking.

---

## 🌐 Base URL
```
http://127.0.0.1:5000
```

---

## 📖 Endpoints Summary

| Endpoint | Method | Description |
|-----------|---------|-------------|
| `/ask` | `POST` | Run full Retrieval-Augmented Generation (RAG) pipeline — retrieve, rerank, and generate an answer. |
| `/ask_llm` | `POST` | Send a direct prompt to the LLM (without additional system prompt). |
| `/health` | `GET` | Check API and Ollama health status. |

---

## 🔹 `POST /ask`

**Description**  
Runs the full RAG pipeline to answer questions about Eluvio using scraped and indexed public content.  
Internally performs:
1. Hybrid retrieval (BM25 + FAISS)
2. Reciprocal Rank Fusion
3. LLM reranking
4. Context-grounded answer generation

**Request**

```bash
    curl -X POST http://127.0.0.1:5000/ask -H "Content-Type: application/json" -d '{"prompt": "What anti-piracy feature is embedded in the Eluvio Fabric?"}'
```

**Request Body**
| Field | Type | Required | Description |
|:------|:-----|:----------|:-------------|
| `prompt` | string | ✅ | The user’s question to be answered. |

**Response Example**
```json
{
  "response": "The anti-piracy feature embedded in the Eluvio Fabric is forensic watermarking. According to [1], NAGRA's forensic watermarking solution has been integrated into the Eluvio Content Fabric as part of an end-to-end trustless content security model. Aditionally, Eluvio provides end-to-end content security and anti-piracy protection, including strong encryption, DRM (Digital Rights Management), forensic watermarking, and dynamic authorization per-offering, including geo-blocking and rights control [2]. Sources:[1] URL: https://eluv.io/about/news/2023-09-06-nagra-and-eluvio-integration [2] Eluvio is the creator of the “Content Fabric,” a decentralized, protocol‑level content distribution and storage system. — URL: http://eluv.io"
  "citations": [
    {"n": 1, "url": "URL: https://eluv.io/about/news/2023-09-06-nagra-and-eluvio-integration"}, 
    {"n": 2, "url": "URL: http://eluv.io"}
  ],
  "latency_ms": 6423,
}
```
