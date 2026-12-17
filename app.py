import json
from pathlib import Path

import pandas as pd
import streamlit as st

from guards import guard
from rag import build_chunks, answer_question
from mock_llm import FALLBACK, REFUSAL


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT / "outputs"


st.set_page_config(
    page_title="Airtel Care Desk",
    page_icon="📞",
    layout="centered"
)


@st.cache_resource
def load_care_resources():
    """Load the knowledge articles and build the chunk store once."""
    articles = pd.read_csv(DATA / "kb_articles.csv").fillna("")

    choice_path = OUT / "rag_choice.json"
    with choice_path.open("r", encoding="utf-8") as file:
        choice = json.load(file)

    chunks = build_chunks(articles, choice["strategy"])

    return chunks, choice


def get_answer(question, chunks, choice):
    """Answer using the selected E2 retrieval configuration."""
    return answer_question(
        question,
        chunks,
        k=choice["k"],
        threshold=choice["threshold"]
    )


if "history" not in st.session_state:
    st.session_state.history = []


st.title("Airtel Customer Care Desk")
st.caption("Offline customer support assistant")


# Load the knowledge base and selected retrieval settings.
chunks, choice = load_care_resources()


question = st.text_input(
    "Ask the care desk",
    key="question"
)

if st.button("Ask", key="ask"):
    decision = guard(question)

    if decision != "allow":
        message = f"Blocked: {decision}"
        st.warning(message)

    else:
        answer = get_answer(question, chunks, choice)

        if answer in (FALLBACK, REFUSAL):
            message = answer
            st.error(answer)
        else:
            message = answer
            st.success(answer)

    # Save every submitted question and its outcome.
    st.session_state.history.append({
        "question": question,
        "outcome": message
    })


# Show previous questions in the sidebar.
st.sidebar.title("Question History")

if not st.session_state.history:
    st.sidebar.caption("No questions asked yet.")
else:
    for number, item in enumerate(st.session_state.history, start=1):
        st.sidebar.markdown(f"**Question {number}:**")
        st.sidebar.write(item["question"])
        st.sidebar.markdown(f"**Outcome:** {item['outcome']}")
        st.sidebar.divider()
