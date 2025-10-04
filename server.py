
from flask import Flask, request, jsonify, Response
import traceback, time, requests
from rag.generate import answer as rag_answer
from collections import OrderedDict
import json

OLLAMA_URL = "http://localhost:11434/api/generate"
GEN_MODEL = "llama3.2:3b"

app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False

def call_llm(prompt: str, max_tokens: int = 256, temperature: float = 0.1) -> str:
    """Direct call to Ollama LLM without retrieval or extra system prompt."""
    resp = requests.post(
        OLLAMA_URL,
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
        timeout=60
    )
    resp.raise_for_status()
    return resp.json().get("response", "").strip()

def ask_agent(prompt: str) -> dict:
    q = (prompt or "").strip()
    if not q:
        return {
            "response": "Please provide a non-empty question.",
            "citations": [],
        }

    try:
        out = rag_answer(q)
        out.setdefault("response", "")
        out.setdefault("citations", [])
        out.setdefault("used_chunks", 0)
        return out
    except Exception as e:
        print("ERROR in ask_agent:", e)
        traceback.print_exc()
        return {
            "response": "Sorry — something went wrong while generating the answer.",
            "citations": [],
            "error": str(e)
        }

@app.route("/ask", methods=["POST"])
def ask():
    try:
        data = request.get_json(force=True, silent=True) or {}
        prompt = data.get("prompt", "")
        t0 = time.time()
        result = ask_agent(prompt)
        result["latency_ms"] = int((time.time() - t0) * 1000)

        ordered = OrderedDict()
        ordered["response"] = result.get("response")
        ordered["citations"] = result.get("citations", [])
        ordered["latency_ms"] = result.get("latency_ms")
        # keep extra fields (markdown/html) if present
        if "response_markdown" in result: ordered["response_markdown"] = result["response_markdown"]
        if "response_html" in result: ordered["response_html"] = result["response_html"]

        return Response(
            json.dumps(ordered, ensure_ascii=False),
            mimetype="application/json"
        )
    except Exception as e:
        print("ERROR in /ask:", e)
        traceback.print_exc()
        return jsonify({"response": "Bad request.", "citations": [], "used_chunks": 0}), 400


@app.route("/ask_llm", methods=["POST"])
def ask_llm():
    try:
        data = request.get_json(force=True, silent=True) or {}
        prompt = data.get("prompt", "").strip()
        if not prompt:
            return jsonify({"response": "Empty prompt."}), 400

        t0 = time.time()
        result = call_llm(prompt, max_tokens=512, temperature=0.01)
        latency = int((time.time() - t0) * 1000)

        return jsonify({
            "response": result,
            "latency_ms": latency
        })
    except Exception as e:
        print("ERROR in /ask_llm:", e)
        traceback.print_exc()
        return jsonify({"response": f"Error: {e}"}), 500


@app.route("/health", methods=["GET"])
def health():
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
        ok = r.status_code == 200
    except Exception:
        ok = False
    return jsonify({"status": "ok" if ok else "degraded", "ollama": ok})   

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
