"""Stage 3: turn a raw lesson transcript into structured learning data.

The LLM is asked (in JSON mode) for the dialogues, vocabulary and grammar
points of the lesson; the answer is then validated and normalised so the rest
of the app never has to deal with missing or malformed fields.
"""
import json
import os
from typing import Dict, List, Optional

try:
    from backend.config import STRUCTURED_DIR
except ImportError:  # run as a script from backend/
    from config import STRUCTURED_DIR

MAX_TRANSCRIPT_CHARS = 20000
LEVELS = {"A1", "A2", "B1", "B2", "C1", "C2"}

SYSTEM_PROMPT = (
    "You extract learning material from German lesson transcripts. "
    "Answer with a single JSON object and nothing else."
)

PROMPT_TEMPLATE = """Extract the learning content of this German lesson transcript.

Return a JSON object with exactly these keys:
- "topic": short English title of the lesson
- "level": CEFR level of the German used (A1, A2, B1, B2, C1 or C2)
- "dialogues": list of {{"situation": str, "lines": [{{"speaker": str, "german": str, "english": str}}]}}
  Only include German dialogue lines that are actually in the transcript; translate each line to English.
- "vocabulary": list of {{"german": str, "english": str, "part_of_speech": str}}
  Key words of the lesson. Give nouns with their article (e.g. "der Bahnhof").
- "grammar_points": list of short English explanations of the grammar the lesson teaches

Use empty lists when the transcript has none.

Transcript:
\"\"\"
{transcript}
\"\"\""""


def _str(value) -> str:
    return value.strip() if isinstance(value, str) else ""


def normalize(data: Optional[Dict]) -> Dict:
    """Keep only well-formed entries and fill defaults for missing keys."""
    data = data if isinstance(data, dict) else {}

    dialogues = []
    for d in data.get("dialogues") or []:
        if not isinstance(d, dict):
            continue
        lines = []
        for line in d.get("lines") or []:
            if isinstance(line, dict) and _str(line.get("german")):
                lines.append({
                    "speaker": _str(line.get("speaker")) or "?",
                    "german": _str(line.get("german")),
                    "english": _str(line.get("english")),
                })
        if lines:
            dialogues.append({"situation": _str(d.get("situation")), "lines": lines})

    vocabulary, seen = [], set()
    for v in data.get("vocabulary") or []:
        if not isinstance(v, dict):
            continue
        german, english = _str(v.get("german")), _str(v.get("english"))
        if german and english and german.lower() not in seen:
            seen.add(german.lower())
            vocabulary.append({
                "german": german,
                "english": english,
                "part_of_speech": _str(v.get("part_of_speech")),
            })

    level = _str(data.get("level")).upper()
    return {
        "topic": _str(data.get("topic")) or "Untitled lesson",
        "level": level if level in LEVELS else "unknown",
        "dialogues": dialogues,
        "vocabulary": vocabulary,
        "grammar_points": [_str(g) for g in data.get("grammar_points") or [] if _str(g)],
    }


def extract_structured_data(chat, transcript: str) -> Optional[Dict]:
    """Ask the LLM for the structured lesson. `chat` is a backend.chat.MistralChat."""
    if not transcript or not transcript.strip():
        return None
    prompt = PROMPT_TEMPLATE.format(transcript=transcript[:MAX_TRANSCRIPT_CHARS])
    raw = chat.generate_json(prompt, temperature=0.1, system=SYSTEM_PROMPT)
    if raw is None:
        return None
    return normalize(raw)


def save_structured_data(data: Dict, name: str, directory: str = STRUCTURED_DIR) -> str:
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, f"{name}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path


def list_structured_lessons(directory: str = STRUCTURED_DIR) -> List[str]:
    if not os.path.isdir(directory):
        return []
    return sorted(f[:-5] for f in os.listdir(directory) if f.endswith(".json"))


def load_structured_data(name: str, directory: str = STRUCTURED_DIR) -> Optional[Dict]:
    path = os.path.join(directory, f"{name}.json")
    if not os.path.isfile(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return normalize(json.load(f))


if __name__ == "__main__":
    import sys

    from chat import MistralChat
    from config import TRANSCRIPTS_DIR

    if len(sys.argv) != 2:
        sys.exit("usage: python backend/structured_data.py <video_id>")
    video_id = sys.argv[1]
    with open(os.path.join(TRANSCRIPTS_DIR, f"{video_id}.txt"), encoding="utf-8") as f:
        result = extract_structured_data(MistralChat(), f.read())
    if result is None:
        sys.exit("Extraction failed")
    print(f"Saved to {save_structured_data(result, video_id)}")
    print(json.dumps(result, ensure_ascii=False, indent=2))
