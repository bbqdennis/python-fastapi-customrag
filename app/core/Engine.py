import os
import re
from datetime import datetime, timezone
from typing import Dict, List, Optional

import requests

from data.Settings import AI_API_KEY, AI_ENABLED, AI_MODEL, AI_PROVIDER

# Set to True to enable stopword filtering in _tokenize.
USE_STOPWORDS = True
# Set to True to sanitize AI responses in answer().
USE_SANITIZE_RESPONSE = True

SYSTEM_PROMPT = (
    "You are a strict question-answering assistant. You must answer ONLY using the\n"
    "provided CONTEXT.\n"
    "If the answer is not explicitly present in the CONTEXT, output exactly: NONE.\n"
    "Do not infer, guess, or use outside knowledge."
)


class BaseProvider:
    def generate(self, prompt: str) -> str:
        raise NotImplementedError


class MockProvider(BaseProvider):
    def generate(self, prompt: str) -> str:
        print("[MockProvider] Prompt:")
        print(prompt)
        if "CONTEXT:" not in prompt:
            return "NONE"
        context = prompt.split("CONTEXT:", 1)[1]
        if "OUTPUT" in context:
            context = context.split("OUTPUT", 1)[0]
        context = context.strip()
        if not context:
            return "NONE"
        return context


class GeminiProvider(BaseProvider):
    def __init__(self, api_key: str, model: Optional[str]) -> None:
        self._api_key = api_key
        self._model = model or AI_MODEL or "gemini-flash-lite-latest"

    def generate(self, prompt: str) -> str:
        print("[GeminiProvider] Prompt:")
        print(prompt)
        # Gemini generateContent API expects system/user parts.
        # we locked the temperature to 0 for more deterministic output.
        # we locked the max_output_tokens to 128 to limit response length for almost 60 words.
        headers = {"Content-Type": "application/json"}
        payload = {
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generation_config": {"temperature": 0, "max_output_tokens": 128},
        }
        endpoint = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._model}:generateContent?key={self._api_key}"
        )
        response = requests.post(endpoint, json=payload, headers=headers, timeout=30)
        response.raise_for_status()
        data = response.json()
        answer = data["candidates"][0]["content"]["parts"][0]["text"]
        #print(f"[GeminiProvider] raw data: {data}")
        print(f"[GeminiProvider] Answer: {answer}")
        return answer


class LocalProvider(MockProvider):
    def __init__(self, model: Optional[str]) -> None:
        print("enter [LocalProvider] redirect to MockProvider...")
        pass


class RetrievalEngine:
    def __init__(self, collection, docs_dir: str) -> None:
        self._collection = collection
        self._docs_dir = docs_dir

    def _chunk_text(
        self, text: str, max_chars: int = 1000, min_chars: int = 200, overlap: int = 200
    ) -> List[str]:
        # Normalize and chunk text into paragraph/semantic units with overlap.
        if not text:
            return [""]
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        normalized = re.sub(r"\n{3,}", "\n\n", normalized)
        overlap = max(0, min(overlap, max_chars - 1))
        min_chars = max(1, min(min_chars, max_chars))
        paragraphs = [part.strip() for part in re.split(r"\n\n+", normalized) if part.strip()]
        if not paragraphs:
            return [normalized.strip()]
        chunks = []
        current = ""
        for paragraph in paragraphs:
            separator = "\n\n" if current else ""
            if len(current) + len(separator) + len(paragraph) <= max_chars:
                current = f"{current}{separator}{paragraph}"
                continue
            if current:
                chunks.append(current)
                if overlap:
                    current = self._select_overlap(current, overlap)
                else:
                    current = ""
                current = current.strip()
            if len(paragraph) <= max_chars - len(current) - (2 if current else 0):
                separator = "\n\n" if current else ""
                current = f"{current}{separator}{paragraph}"
                continue
            if current:
                chunks.append(current)
                current = ""
            for chunk in self._split_with_overlap(paragraph, max_chars, min_chars, overlap):
                chunks.append(chunk)
        if current:
            chunks.append(current)
        return chunks

    def _split_with_overlap(self, text: str, max_chars: int, min_chars: int, overlap: int) -> List[str]:
        # Split long blocks with sentence/space boundaries, then apply overlap.
        chunks = []
        index = 0
        length = len(text)
        overlap = max(0, min(overlap, max_chars - 1))
        while index < length:
            end = min(index + max_chars, length)
            slice_text = text[index:end]
            cut = None
            if end < length:
                cut = self._find_sentence_boundary(slice_text, min_chars)
                if cut is None:
                    for i in range(len(slice_text) - 1, -1, -1):
                        if slice_text[i].isspace() and i >= min_chars:
                            cut = i
                            break
            if cut is not None and cut > 0:
                end = index + cut
                slice_text = text[index:end]
            chunk = slice_text.strip()
            if chunk:
                chunks.append(chunk)
            if end <= index:
                end = min(index + max_chars, length)
            overlap_text = self._select_overlap(text[index:end], overlap) if overlap else ""
            next_index = end - len(overlap_text) if overlap_text else end
            if next_index <= index:
                next_index = end
            index = next_index
        return chunks

    def _find_sentence_boundary(self, text: str, min_chars: int) -> Optional[int]:
        # Prefer sentence-ending punctuation when splitting long segments.
        for i in range(len(text) - 1, min_chars - 1, -1):
            if text[i] not in {" ", "\n", "\t"}:
                continue
            if i == 0:
                continue
            if text[i - 1] in {".", "!", "?"}:
                return i
        return None

    def _select_overlap(self, text: str, max_len: int) -> str:
        # Pick overlap slice on paragraph/line/sentence/space boundaries when possible.
        if not text or max_len <= 0:
            return ""
        window = text[-max_len:]
        start = None
        idx = window.find("\n\n")
        if idx != -1:
            start = idx + 2
        if start is None:
            idx = window.find("\n")
            if idx != -1:
                start = idx + 1
        if start is None:
            match = re.search(r"[.!?]\s+", window)
            if match:
                start = match.end()
        if start is None:
            match = re.search(r"\s", window)
            if match:
                start = match.end()
        if start is None:
            start = 0
        return window[start:]

    def add_file(self, filename: str, content_bytes: bytes, content_type: Optional[str]) -> Dict[str, str]:
        # Persist original file and store chunked content for retrieval.
        safe_name = os.path.basename(filename)
        if not safe_name:
            raise ValueError("Invalid filename")
        os.makedirs(self._docs_dir, exist_ok=True)
        content_text = content_bytes.decode("utf-8", errors="ignore")
        file_path = os.path.join(self._docs_dir, safe_name)
        with open(file_path, "wb") as handle:
            handle.write(content_bytes)
        chunks = self._chunk_text(content_text, max_chars=1000, min_chars=300, overlap=200)
        self._collection.delete_many({"filename": safe_name})
        documents = []
        for index, chunk in enumerate(chunks):
            documents.append(
                {
                    "filename": safe_name,
                    "chunk_index": index,
                    "content": chunk,
                    "content_type": content_type,
                    "updated_at": datetime.now(timezone.utc),
                }
            )
        if documents:
            self._collection.insert_many(documents)
        return {"status": "ok", "document": safe_name, "path": file_path, "chunks": len(chunks)}

    def _tokenize(self, text: str) -> List[str]:
        # Normalize query and filter stopwords before scoring.
        normalized = text.lower()
        normalized = re.sub(r"[^a-z0-9\\s]", " ", normalized)
        normalized = re.sub(r"\\s+", " ", normalized).strip()
        tokens = re.findall(r"[a-z0-9]+", normalized)
        if not USE_STOPWORDS:
            return sorted(set(tokens))
        # for simplicity, a small hardcoded stopword list
        stopwords = {
            "a",
            "an",
            "and",
            "are",
            "as",
            "at",
            "be",
            "by",
            "for",
            "from",
            "has",
            "he",
            "in",
            "is",
            "it",
            "its",
            "of",
            "on",
            "that",
            "the",
            "to",
            "was",
            "were",
            "will",
            "with",
        }
        filtered = [token for token in tokens if token not in stopwords]
        return sorted(set(filtered))

    def _score(self, content: str, words: List[str]) -> int:
        # Score by count of unique query tokens present.
        if not words:
            return 0
        content_lower = content.lower()
        score = 0
        for word in words:
            if re.search(rf"\b{re.escape(word)}\b", content_lower):
                score += 1
        return score

    def _snippet(self, content: str, words: List[str], max_chars: Optional[int] = None) -> str:
        # Return full chunk by default; optional max_chars trims near first hit.
        if not content:
            return ""
        if max_chars is None:
            return content.strip()
        content_lower = content.lower()
        positions = [content_lower.find(word) for word in words if content_lower.find(word) != -1]
        start = max(0, min(positions) - 80) if positions else 0
        end = min(len(content), start + max_chars)
        return content[start:end].strip()

    def search(self, query: str) -> List[Dict[str, object]]:
        # Deterministic retrieval layer (no AI).
        print(f"[search] Raw query: {query}")
        words = self._tokenize(query)
        print(f"[search] Query tokens: {words}")
        matches = []
        for doc in self._collection.find({}, {"filename": 1, "content": 1}):
            content = doc.get("content", "")
            #print(f"[search] Doc content: {content}")
            score = self._score(content, words)
            if score <= 0:
                continue
            matches.append(
                {
                    "document": doc.get("filename", ""),
                    "snippet": self._snippet(content, words, max_chars=None),
                    "score": score,
                }
            )
        print(f"[search] Matches found: {len(matches)}")
        matches.sort(key=lambda item: (-item["score"], item["document"]))
        return matches[:3]

    def _build_prompt(self, query: str, snippet: str) -> str:
        # Required prompt format for constrained answering.
        return f"QUESTION: {query}\nCONTEXT: {snippet}\nOUTPUT (answer or NONE only):"

    def _provider(self) -> BaseProvider:
        # Select configured AI provider; raise if misconfigured.
        provider = (AI_PROVIDER or "").lower().strip()
        if provider == "mock":
            return MockProvider()
        if provider == "gemini":
            if not AI_API_KEY:
                raise ValueError("AI_API_KEY is required for gemini provider")
            return GeminiProvider(AI_API_KEY, AI_MODEL)
        if provider == "local":
            return LocalProvider(AI_MODEL)
        raise ValueError("AI_PROVIDER must be one of: mock, gemini, local")

    def _sanitize_response(self, text: str) -> str:
        # Enforce max length and single-line output.
        cleaned = (text or "").strip()
        if not cleaned:
            return "NONE"
        # Collapse all whitespace (including newlines) into single spaces.
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        words = cleaned.split()
        if len(words) > 60:
            cleaned = " ".join(words[:60]).rstrip() + " ..."
        return cleaned or "NONE"

    def answer(self, query: str) -> Dict[str, str]:
        # Use retrieval result and optional AI layer to answer.
        matches = self.search(query)
        if not matches:
            return {"response": "NONE", "document": "NONE"}
        top = matches[0]
        document = top.get("document", "")
        snippet = top.get("snippet", "")
        print(f"[answer] snippet: {snippet}")

        # Bypass AI layer if disabled.
        if not AI_ENABLED:
            print(f"[answer] NO AI_ENABLED returning snippet directly.")
            return {"response": snippet or "NONE", "document": document or "NONE"}
        
        # Build prompt and query AI provider.
        prompt = self._build_prompt(query, snippet)
        provider = self._provider()
        response = provider.generate(prompt)
        # Sanitize AI response.
        print(f"[answer] AI response: {response}")
        if USE_SANITIZE_RESPONSE:
            sanitize_response = self._sanitize_response(response)
            print(f"[answer] AI sanitize_response: {sanitize_response}")
            return {"response": sanitize_response, "document": document or "NONE"}
        raw_response = (response or "").strip()
        return {"response": raw_response or "NONE", "document": document or "NONE"}
