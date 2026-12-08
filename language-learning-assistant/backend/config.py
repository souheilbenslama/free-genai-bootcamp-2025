"""Data folders, anchored to the language-learning-assistant directory so the
app and the CLIs find the same files whatever directory they are started from."""
import os

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRANSCRIPTS_DIR = os.path.join(APP_DIR, "transcripts")
STRUCTURED_DIR = os.path.join(APP_DIR, "structured")
CHROMA_DIR = os.path.join(APP_DIR, "chroma_db")
