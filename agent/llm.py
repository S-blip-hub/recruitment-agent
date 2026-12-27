"""Client for any OpenAI-compatible chat server (a local Ollama, Groq, Gemini ...), set by three environment variables:
LLM_BASE_URL, LLM_MODEL and, for hosted services, LLM_API_KEY. Every call is logged, so cost can be reported."""
import json, os, time, urllib.request


class ModelError(RuntimeError):
    pass


class Model:
    def __init__(self, base=None, name=None, key=None, timeout=300):
        self.base, self.name = (base or os.environ["LLM_BASE_URL"]).rstrip("/"), name or os.environ["LLM_MODEL"]
        self.key, self.timeout, self.log = key or os.getenv("LLM_API_KEY"), timeout, []

    def _post(self, path, body):
        head = {"Content-Type": "application/json", **({"Authorization": f"Bearer {self.key}"} if self.key else {})}
        with urllib.request.urlopen(urllib.request.Request(self.base + path, json.dumps(body).encode(), head), timeout=self.timeout) as r:
            return json.load(r)

    def ask(self, system: str, user: str, schema: dict, tries: int = 2, max_tokens: int = 1200) -> dict:
        """One structured answer. A reply that is not valid JSON is tried again, then raised as ModelError."""
        for n in range(tries):
            start = time.time()
            try:
                r = self._post("/chat/completions", {
                    "model": self.name, "temperature": 0, "seed": n, "max_tokens": max_tokens,
                    "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "schema": schema}},
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
                out, use = json.loads(r["choices"][0]["message"]["content"]), r.get("usage", {})
                self.log.append({"ok": True, "seconds": time.time() - start, "tokens": use.get("total_tokens", 0)})
                return out
            except (OSError, ValueError, KeyError, IndexError) as e:
                error = e
                self.log.append({"ok": False, "seconds": time.time() - start, "tokens": 0})
        raise ModelError(f"no usable answer after {tries} tries: {error}")

    def embed(self, texts: list[str], name: str = "bge-m3") -> list[list[float]]:
        out = []
        for i in range(0, len(texts), 32):
            out += [d["embedding"] for d in self._post("/embeddings", {"model": name, "input": texts[i:i + 32]})["data"]]
        return out
