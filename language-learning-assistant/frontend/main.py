import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

from backend.chat import MistralChat
from backend.config import TRANSCRIPTS_DIR
from backend.get_transcript import YouTubeTranscriptDownloader
from backend.practice import generate_exercise, lesson_to_context, vocabulary_quiz
from backend.structured_data import (
    extract_structured_data,
    list_structured_lessons,
    load_structured_data,
    save_structured_data,
)


# Page config
st.set_page_config(
    page_title="German Learning Assistant",
    page_icon="🇩🇪",
    layout="wide"
)

# Initialize session state
for key, default in {
    "transcript": None,
    "video_id": None,
    "structured": None,
    "messages": [],
    "exercise": None,
    "exercise_checked": False,
    "exercise_n": 0,
    "score": {"correct": 0, "total": 0},
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

STAGES = [
    "1. Chat with Nova",
    "2. Raw Transcript",
    "3. Structured Data",
    "4. RAG Implementation",
    "5. Interactive Learning",
]


def get_chat():
    """Return the shared MistralChat, or stop the page with a clear message."""
    if "mistral_chat" not in st.session_state:
        try:
            st.session_state.mistral_chat = MistralChat()
        except RuntimeError as e:
            st.error(str(e))
            st.stop()
    return st.session_state.mistral_chat


@st.cache_resource
def get_rag():
    # imported here so the other stages still work if chromadb is not installed
    from backend.rag import TranscriptRAG
    return TranscriptRAG()


def saved_transcripts():
    if not os.path.isdir(TRANSCRIPTS_DIR):
        return []
    return sorted(f[:-4] for f in os.listdir(TRANSCRIPTS_DIR) if f.endswith(".txt"))


def render_header():
    """Render the header section"""
    st.title("🇩🇪 German Learning Assistant")
    st.markdown("""
    Transform YouTube transcripts into interactive German learning experiences.

    This tool demonstrates:
    - Base LLM Capabilities
    - Structured extraction with JSON mode
    - RAG (Retrieval Augmented Generation)
    - Mistral AI Integration
    - LLM-generated, validated exercises
    """)


def render_sidebar():
    """Render the sidebar with component selection"""
    with st.sidebar:
        st.header("Development Stages")

        selected_stage = st.radio("Select Stage:", STAGES)

        stage_info = {
            "1. Chat with Nova": """
            **Current Focus:**
            - Basic German learning
            - Understanding LLM capabilities
            - Identifying limitations
            """,

            "2. Raw Transcript": """
            **Current Focus:**
            - YouTube transcript download
            - Raw text visualization
            - Initial data examination
            """,

            "3. Structured Data": """
            **Current Focus:**
            - Dialogue extraction
            - Vocabulary and grammar points
            - JSON mode + validation
            """,

            "4. RAG Implementation": """
            **Current Focus:**
            - Embeddings (ChromaDB)
            - Vector storage
            - Answers grounded in lessons, with sources
            """,

            "5. Interactive Learning": """
            **Current Focus:**
            - Vocabulary quiz from your lessons
            - Generated dialogue / comprehension exercises
            - Instant feedback and score
            """
        }

        st.markdown("---")
        st.markdown(stage_info[selected_stage])

        return selected_stage


# ---------------------------------------------------------------- stage 1

def render_chat_stage():
    """Render an improved chat interface"""
    st.header("Chat with Nova - German Learning Assistant")

    st.markdown("""
Welcome to your German learning assistant! Here you can practice your German skills.
Ask questions about grammar, vocabulary, or get translations and explanations.
""")

    get_chat()

    for message in st.session_state.messages:
        with st.chat_message(message["role"], avatar="🧑‍💻" if message["role"] == "user" else "🤖"):
            st.markdown(message["content"])

    if prompt := st.chat_input("Ask about German language..."):
        process_message(prompt)

    with st.sidebar:
        st.markdown("### Try These Examples")
        example_questions = [
            "How do I say 'Where is the train station?' in German?",
            "Explain the difference between der, die, and das",
            "What's the polite form of essen?",
            "How do I count objects in German?",
            "What's the difference between Hallo and Guten Tag?",
            "How do I ask for directions politely?"
        ]

        for q in example_questions:
            if st.button(q, use_container_width=True, type="secondary"):
                process_message(q)
                st.rerun()

    if st.session_state.messages:
        if st.button("Clear Chat", type="primary"):
            st.session_state.messages = []
            st.rerun()


def process_message(message: str):
    """Process a message and generate a response"""
    st.session_state.messages.append({"role": "user", "content": message})
    with st.chat_message("user", avatar="🧑‍💻"):
        st.markdown(message)

    with st.chat_message("assistant", avatar="🤖"):
        answer = get_chat().generate_text(message)
        if answer:
            st.markdown(answer)
            st.session_state.messages.append({"role": "assistant", "content": answer})
        else:
            st.error("The model did not answer. Check the logs and your API key.")


# ---------------------------------------------------------------- stage 2

def count_characters(text):
    """Count German and total characters in text"""
    if not text:
        return 0, 0

    german_letters = set("äöüÄÖÜß")
    de_chars = sum(1 for char in text if char in german_letters)
    return de_chars, len(text)


def load_transcript(video_id: str):
    with open(os.path.join(TRANSCRIPTS_DIR, f"{video_id}.txt"), encoding="utf-8") as f:
        st.session_state.transcript = f.read()
    st.session_state.video_id = video_id
    st.session_state.structured = load_structured_data(video_id)


def render_transcript_stage():
    """Render the raw transcript stage"""
    st.header("Raw Transcript Processing")

    url = st.text_input(
        "YouTube URL",
        placeholder="Enter a German lesson YouTube URL"
    )

    if url and st.button("Download Transcript"):
        downloader = YouTubeTranscriptDownloader()
        video_id = downloader.extract_video_id(url) or url.strip()
        transcript = downloader.get_transcript(url)  # returns None on any error
        if transcript:
            # saved to disk so stages 3-5 (and the RAG index) can use it
            if downloader.save_transcript(transcript, video_id):
                load_transcript(video_id)
                st.success(f"Transcript downloaded and saved as {video_id}.txt")
            else:
                st.error("Transcript downloaded but could not be saved.")
        else:
            st.error("No transcript found for this video (or the download failed, see the logs).")

    saved = saved_transcripts()
    if saved:
        current = st.session_state.video_id
        choice = st.selectbox("Or open a saved transcript", saved,
                              index=saved.index(current) if current in saved else 0)
        if st.button("Open"):
            load_transcript(choice)
            st.rerun()

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Raw Transcript")
        if st.session_state.transcript:
            st.text_area(
                label="Raw text",
                value=st.session_state.transcript,
                height=400,
                disabled=True
            )
        else:
            st.info("No transcript loaded yet")

    with col2:
        st.subheader("Transcript Stats")
        if st.session_state.transcript:
            de_chars, total_chars = count_characters(st.session_state.transcript)
            total_lines = len(st.session_state.transcript.split('\n'))

            st.metric("Total Characters", total_chars)
            st.metric("German Characters", de_chars)
            st.metric("Total Lines", total_lines)
        else:
            st.info("Load a transcript to see statistics")


# ---------------------------------------------------------------- stage 3

def render_structured_stage():
    """Render the structured data stage"""
    st.header("Structured Data Processing")

    if not st.session_state.transcript:
        st.info("Load a transcript in stage 2 first.")
        return

    st.caption(f"Lesson: {st.session_state.video_id}")
    if st.button("Extract dialogues, vocabulary and grammar", type="primary"):
        with st.spinner("Asking the model for structured data..."):
            data = extract_structured_data(get_chat(), st.session_state.transcript)
        if data is None:
            st.error("Extraction failed: the model did not return valid JSON. Try again.")
        else:
            st.session_state.structured = data
            path = save_structured_data(data, st.session_state.video_id)
            st.success(f"Saved to {os.path.relpath(path)}")

    data = st.session_state.structured
    if not data:
        st.info("No structured data for this lesson yet.")
        return

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Dialogue Extraction")
        st.markdown(f"**{data['topic']}** · level {data['level']}")
        if not data["dialogues"]:
            st.info("No dialogue found in this transcript.")
        for d in data["dialogues"]:
            if d["situation"]:
                st.markdown(f"*{d['situation']}*")
            for line in d["lines"]:
                st.markdown(f"**{line['speaker']}:** {line['german']}  \n"
                            f"<span style='color:gray'>{line['english']}</span>",
                            unsafe_allow_html=True)
            st.markdown("---")
        if data["grammar_points"]:
            st.subheader("Grammar")
            for g in data["grammar_points"]:
                st.markdown(f"- {g}")

    with col2:
        st.subheader("Vocabulary")
        if data["vocabulary"]:
            st.dataframe(data["vocabulary"], use_container_width=True, hide_index=True)
        st.subheader("Data Structure")
        st.json(data, expanded=False)


# ---------------------------------------------------------------- stage 4

def render_rag_stage():
    """Render the RAG implementation stage"""
    st.header("RAG System")

    try:
        rag = get_rag()
    except Exception as e:
        st.error(f"Vector store unavailable: {e}")
        return

    col_a, col_b = st.columns([1, 3])
    with col_a:
        if st.button("Index saved transcripts"):
            with st.spinner("Embedding transcripts..."):
                added = rag.index_directory()
            st.success(f"Indexed {added} chunks")
    with col_b:
        st.caption(f"{rag.collection.count()} chunks in the index, "
                   f"{len(saved_transcripts())} saved transcripts")

    query = st.text_input(
        "Test Query",
        placeholder="Enter a question about German..."
    )
    n_results = st.slider("Chunks to retrieve", 1, 8, 3)

    if not query:
        return
    if rag.collection.count() == 0:
        st.warning("The index is empty: download a transcript in stage 2, then click 'Index saved transcripts'.")
        return

    with st.spinner("Retrieving and generating..."):
        answer, hits = rag.answer(get_chat(), query, n_results)

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Retrieved Context")
        for hit in hits:
            with st.expander(f"{hit['source']} · distance {hit['distance']:.3f}"):
                st.write(hit["text"])

    with col2:
        st.subheader("Generated Response")
        if answer:
            st.markdown(answer)
        else:
            st.error("The model did not answer.")


# ---------------------------------------------------------------- stage 5

def new_exercise(exercise):
    st.session_state.exercise = exercise
    st.session_state.exercise_checked = False
    st.session_state.exercise_n += 1  # fresh radio widget for each exercise


def render_interactive_stage():
    """Render the interactive learning stage"""
    st.header("Interactive Learning")

    practice_type = st.selectbox(
        "Select Practice Type",
        ["Vocabulary Quiz", "Dialogue Practice", "Comprehension"]
    )

    lessons = list_structured_lessons()
    if practice_type == "Vocabulary Quiz":
        if not lessons:
            st.info("Extract structured data from a lesson in stage 3 first.")
            return
        lesson_name = st.selectbox("Lesson", lessons)
        if st.button("New question", type="primary"):
            lesson = load_structured_data(lesson_name)
            exercise = vocabulary_quiz(lesson["vocabulary"])
            if exercise is None:
                st.warning("This lesson has fewer than 4 vocabulary words.")
            new_exercise(exercise)
    else:
        sources = [f"Lesson: {name}" for name in lessons] + ["Search my transcripts (RAG)"]
        source = st.selectbox("Material", sources)
        topic = ""
        if source.startswith("Search"):
            topic = st.text_input("Topic", placeholder="e.g. ordering at a restaurant")
        if st.button("New exercise", type="primary"):
            if source.startswith("Lesson: "):
                context = lesson_to_context(load_structured_data(source[len("Lesson: "):]))
            elif topic:
                try:
                    hits = get_rag().retrieve(topic, n_results=3)
                except Exception as e:
                    st.error(f"Vector store unavailable: {e}")
                    return
                context = "\n".join(h["text"] for h in hits)
            else:
                st.warning("Enter a topic first.")
                return
            if not context:
                st.warning("No lesson material found. Download and index transcripts first (stages 2 and 4).")
                return
            with st.spinner("Writing an exercise..."):
                exercise = generate_exercise(get_chat(), practice_type, context)
            if exercise is None:
                st.error("The model did not return a valid exercise. Try again.")
            new_exercise(exercise)

    exercise = st.session_state.exercise
    col1, col2 = st.columns([2, 1])

    with col1:
        st.subheader("Practice Scenario")
        if not exercise:
            st.info("Click the button above to get an exercise.")
        else:
            if exercise["scenario"]:
                st.markdown(exercise["scenario"])
            st.markdown(f"**{exercise['question']}**")
            selected = st.radio("Choose your answer:", range(len(exercise["options"])),
                                format_func=lambda i: exercise["options"][i],
                                index=None, key=f"answer-{st.session_state.exercise_n}",
                                disabled=st.session_state.exercise_checked)
            if st.button("Check", disabled=selected is None or st.session_state.exercise_checked):
                st.session_state.exercise_checked = True
                st.session_state.exercise_selected = selected
                st.session_state.score["total"] += 1
                if selected == exercise["correct_index"]:
                    st.session_state.score["correct"] += 1
                st.rerun()

    with col2:
        score = st.session_state.score
        st.metric("Score", f"{score['correct']} / {score['total']}")

        st.subheader("Feedback")
        if exercise and st.session_state.exercise_checked:
            right = exercise["options"][exercise["correct_index"]]
            if st.session_state.get("exercise_selected") == exercise["correct_index"]:
                st.success("Correct!")
            else:
                st.error(f"Not quite. Answer: {right}")
            if exercise["explanation"]:
                st.markdown(exercise["explanation"])
        else:
            st.info("Feedback will appear here")


def main():
    render_header()
    selected_stage = render_sidebar()

    if selected_stage == "1. Chat with Nova":
        render_chat_stage()
    elif selected_stage == "2. Raw Transcript":
        render_transcript_stage()
    elif selected_stage == "3. Structured Data":
        render_structured_stage()
    elif selected_stage == "4. RAG Implementation":
        render_rag_stage()
    elif selected_stage == "5. Interactive Learning":
        render_interactive_stage()

    with st.expander("Debug Information"):
        st.json({
            "selected_stage": selected_stage,
            "video_id": st.session_state.video_id,
            "transcript_loaded": st.session_state.transcript is not None,
            "structured_loaded": st.session_state.structured is not None,
            "chat_messages": len(st.session_state.messages)
        })


if __name__ == "__main__":
    main()
