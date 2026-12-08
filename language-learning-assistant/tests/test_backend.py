"""Unit tests for the backend. The LLM is replaced by a fake, so no API key is needed."""
import os
import random
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.chat import parse_json
from backend.practice import generate_exercise, lesson_to_context, validate_exercise, vocabulary_quiz
from backend.rag import TranscriptRAG, build_prompt, chunk_text
from backend.structured_data import extract_structured_data, normalize


class FakeChat:
    """Returns canned answers in order, like MistralChat.generate_json / generate_text."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.prompts = []

    def generate_json(self, prompt, temperature=0.2, system=None):
        self.prompts.append(prompt)
        return self.answers.pop(0)

    def generate_text(self, prompt, temperature=0.7, system=None):
        self.prompts.append(prompt)
        return self.answers.pop(0)


VALID_EXERCISE = {
    "scenario": "Im Café",
    "question": "What do you say?",
    "options": ["Ich möchte einen Kaffee.", "Ich möchte ein Kaffee.", "Ich möchten Kaffee.", "Möchte ich Kaffee."],
    "correct_index": 0,
    "explanation": "Kaffee is masculine: einen in the accusative.",
}

VOCAB = [
    {"german": "der Bahnhof", "english": "station", "part_of_speech": "noun"},
    {"german": "die Fahrkarte", "english": "ticket", "part_of_speech": "noun"},
    {"german": "fahren", "english": "to drive", "part_of_speech": "verb"},
    {"german": "das Gleis", "english": "platform", "part_of_speech": "noun"},
    {"german": "pünktlich", "english": "on time", "part_of_speech": "adjective"},
]


# ---- chat.parse_json

def test_parse_json_plain_fenced_and_embedded():
    assert parse_json('{"a": 1}') == {"a": 1}
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json('Here you go: {"a": 1} done') == {"a": 1}


@pytest.mark.parametrize("bad", ["", "not json", "[1, 2]", "{broken"])
def test_parse_json_rejects_garbage(bad):
    assert parse_json(bad) is None


# ---- rag

def test_chunk_text_overlaps_and_covers_every_line():
    text = "\n".join(f"line {i}" for i in range(20))
    chunks = chunk_text(text, max_lines=8, overlap=2)
    assert chunks[0].startswith("line 0") and "line 7" in chunks[0]
    assert chunks[1].startswith("line 6")  # 2 lines of overlap
    assert chunks[-1].endswith("line 19")


def test_chunk_text_short_and_empty():
    assert chunk_text("") == []
    assert chunk_text("Hallo\n\nTschüss") == ["Hallo Tschüss"]


def test_build_prompt_includes_sources():
    prompt = build_prompt("Wie grüßt man?", [{"source": "abc", "text": "Guten Tag"}])
    assert "[abc] Guten Tag" in prompt and "Wie grüßt man?" in prompt


def test_rag_index_retrieve_and_answer(tmp_path):
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    (transcripts / "food.txt").write_text("Ich möchte einen Kaffee bestellen.\nDie Rechnung, bitte.\n", encoding="utf-8")
    (transcripts / "travel.txt").write_text("Wo ist der Bahnhof?\nEine Fahrkarte nach Berlin, bitte.\n", encoding="utf-8")

    rag = TranscriptRAG(db_dir=str(tmp_path / "db"))
    assert rag.index_directory(str(transcripts)) == 2
    assert rag.index_directory(str(transcripts)) == 2  # upsert: re-indexing adds no duplicates
    assert rag.collection.count() == 2

    hits = rag.retrieve("Where is the train station? Bahnhof Fahrkarte", n_results=1)
    assert hits[0]["source"] == "travel"

    chat = FakeChat(["Man sagt: Wo ist der Bahnhof?"])
    answer, hits = rag.answer(chat, "Bahnhof", n_results=2)
    assert answer.startswith("Man sagt") and len(hits) == 2
    assert "[travel]" in chat.prompts[0]


# ---- structured data

def test_normalize_drops_malformed_entries():
    raw = {
        "topic": " At the station ",
        "level": "a2",
        "dialogues": [
            {"situation": "Ticket office", "lines": [{"speaker": "A", "german": "Hallo", "english": "Hello"},
                                                    {"speaker": "B", "german": ""}, "oops"]},
            {"situation": "empty", "lines": []},
        ],
        "vocabulary": [VOCAB[0], {"german": "Der Bahnhof", "english": "dup"}, {"german": "x"}, 3],
        "grammar_points": ["Accusative after 'nach'?", "", None],
    }
    data = normalize(raw)
    assert data["topic"] == "At the station" and data["level"] == "A2"
    assert len(data["dialogues"]) == 1 and len(data["dialogues"][0]["lines"]) == 1
    assert [v["german"] for v in data["vocabulary"]] == ["der Bahnhof"]
    assert data["grammar_points"] == ["Accusative after 'nach'?"]


def test_normalize_defaults():
    assert normalize(None) == {"topic": "Untitled lesson", "level": "unknown",
                               "dialogues": [], "vocabulary": [], "grammar_points": []}


def test_extract_structured_data_uses_llm_and_handles_failure():
    assert extract_structured_data(FakeChat([{"topic": "T", "level": "B1"}]), "Hallo")["level"] == "B1"
    assert extract_structured_data(FakeChat([None]), "Hallo") is None
    assert extract_structured_data(FakeChat([]), "   ") is None  # no LLM call for empty input


# ---- practice

def test_validate_exercise_accepts_valid_and_string_index():
    assert validate_exercise(VALID_EXERCISE)["correct_index"] == 0
    assert validate_exercise({**VALID_EXERCISE, "correct_index": "2"})["correct_index"] == 2


@pytest.mark.parametrize("change", [
    {"options": ["a", "b", "c"]},
    {"options": ["a", "a", "b", "c"]},
    {"options": ["a", "b", "c", ""]},
    {"correct_index": 4},
    {"correct_index": True},
    {"question": ""},
])
def test_validate_exercise_rejects_invalid(change):
    assert validate_exercise({**VALID_EXERCISE, **change}) is None


def test_vocabulary_quiz_is_consistent():
    for seed in range(20):
        quiz = vocabulary_quiz(VOCAB, random.Random(seed))
        assert len(set(quiz["options"])) == 4
        target = next(v for v in VOCAB if v["german"] in quiz["question"])
        assert quiz["options"][quiz["correct_index"]] == target["english"]


def test_vocabulary_quiz_needs_four_words():
    assert vocabulary_quiz(VOCAB[:3]) is None


def test_generate_exercise_retries_until_valid():
    chat = FakeChat([{"options": []}, VALID_EXERCISE])
    assert generate_exercise(chat, "Dialogue Practice", "Kaffee")["question"] == "What do you say?"
    assert len(chat.prompts) == 2
    assert generate_exercise(FakeChat([None, None, None]), "Comprehension", "Kaffee") is None
    assert generate_exercise(FakeChat([]), "Unknown type", "Kaffee") is None


def test_lesson_to_context():
    lesson = normalize({"dialogues": [{"situation": "Café", "lines": [{"speaker": "A", "german": "Hallo"}]}],
                        "vocabulary": VOCAB[:1], "grammar_points": ["Du vs Sie"]})
    assert lesson_to_context(lesson) == "Situation: Café\nA: Hallo\nVocabulary: der Bahnhof = station\nGrammar: Du vs Sie"
