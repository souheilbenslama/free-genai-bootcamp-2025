"""Stage 5: multiple-choice exercises built from the learner's own lessons.

- Vocabulary quiz: built locally from the structured vocabulary of a lesson
  (no LLM call, so it is instant and always correct).
- Dialogue practice / comprehension: the LLM writes a question grounded in
  lesson excerpts (from a structured lesson or from RAG retrieval); the answer
  is validated before it is shown.
"""
import random
from typing import Dict, List, Optional

OPTION_COUNT = 4

SYSTEM_PROMPT = (
    "You are a German teacher writing multiple-choice exercises. "
    "Answer with a single JSON object and nothing else."
)

PROMPTS = {
    "Dialogue Practice": (
        "Using the lesson material below, write a short everyday situation (in English) and ask the learner "
        "which German sentence is the most natural thing to say next. All options must be German sentences; "
        "exactly one is correct, the others contain typical learner mistakes (word order, case, wrong verb form)."
    ),
    "Comprehension": (
        "Using the lesson material below, quote or paraphrase a short German passage as the scenario and ask "
        "an English question about its meaning. Options are in English; exactly one is correct."
    ),
}

JSON_SPEC = (
    'Return {"scenario": str, "question": str, "options": [4 strings], '
    '"correct_index": int (0-3), "explanation": str (in English, why the answer is right)}.'
)


def validate_exercise(data: Optional[Dict]) -> Optional[Dict]:
    """Return a clean exercise, or None if the LLM answer is not usable."""
    if not isinstance(data, dict):
        return None
    options = data.get("options")
    if not isinstance(options, list) or len(options) != OPTION_COUNT:
        return None
    options = [o.strip() if isinstance(o, str) else "" for o in options]
    if not all(options) or len(set(o.lower() for o in options)) != OPTION_COUNT:
        return None
    index = data.get("correct_index")
    if isinstance(index, str) and index.strip().isdigit():
        index = int(index)
    if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < OPTION_COUNT:
        return None
    question = data.get("question")
    if not isinstance(question, str) or not question.strip():
        return None
    return {
        "scenario": str(data.get("scenario") or "").strip(),
        "question": question.strip(),
        "options": options,
        "correct_index": index,
        "explanation": str(data.get("explanation") or "").strip(),
    }


def vocabulary_quiz(vocabulary: List[Dict], rng: Optional[random.Random] = None) -> Optional[Dict]:
    """Pick a word and three distractor translations from the same lesson."""
    rng = rng or random.Random()
    by_english = {}
    for v in vocabulary:
        by_english.setdefault(v["english"].lower(), v)
    words = list(by_english.values())
    if len(words) < OPTION_COUNT:
        return None
    picked = rng.sample(words, OPTION_COUNT)
    target = picked[0]
    options = [w["english"] for w in picked]
    rng.shuffle(options)
    return {
        "scenario": "",
        "question": f"What does **{target['german']}** mean?",
        "options": options,
        "correct_index": options.index(target["english"]),
        "explanation": f"{target['german']} = {target['english']}"
                       + (f" ({target['part_of_speech']})" if target.get("part_of_speech") else ""),
    }


def lesson_to_context(lesson: Dict, max_lines: int = 40) -> str:
    """Flatten a structured lesson into prompt context."""
    parts = []
    for d in lesson.get("dialogues", []):
        if d.get("situation"):
            parts.append(f"Situation: {d['situation']}")
        parts.extend(f"{line['speaker']}: {line['german']}" for line in d["lines"])
    parts.extend(f"Vocabulary: {v['german']} = {v['english']}" for v in lesson.get("vocabulary", []))
    parts.extend(f"Grammar: {g}" for g in lesson.get("grammar_points", []))
    return "\n".join(parts[:max_lines])


def generate_exercise(chat, practice_type: str, context: str, retries: int = 2) -> Optional[Dict]:
    """Ask the LLM for an exercise grounded in `context`; retry if the JSON is invalid."""
    if practice_type not in PROMPTS or not context.strip():
        return None
    prompt = f"{PROMPTS[practice_type]}\n{JSON_SPEC}\n\nLesson material:\n\"\"\"\n{context}\n\"\"\""
    for _ in range(retries + 1):
        exercise = validate_exercise(chat.generate_json(prompt, temperature=0.8, system=SYSTEM_PROMPT))
        if exercise:
            return exercise
    return None
