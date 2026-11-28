"""Streamlit client for the DocuMind API."""
import os

import httpx
import streamlit as st


API_URL = os.getenv("DOCUMIND_API_URL", "http://127.0.0.1:8000").rstrip("/")


def submit(path: str, **kwargs) -> dict | None:
    try:
        response = httpx.post(API_URL + path, timeout=90, **kwargs)
    except httpx.RequestError:
        st.error("Could not reach DocuMind. Check that the API is running and try again.")
        return None
    if response.is_error:
        try:
            detail = response.json().get("detail")
        except (ValueError, AttributeError):
            detail = None
        st.error(detail if isinstance(detail, str) else "The API could not complete this request.")
        return None
    return response.json()


def main() -> None:
    st.set_page_config(page_title="DocuMind", layout="centered")
    st.title("DocuMind")
    st.caption("Ask questions about your documents and see the passages behind each answer.")

    st.subheader("Add a document")
    with st.form("upload"):
        file = st.file_uploader("PDF, TXT, or Markdown", type=["pdf", "txt", "md"])
        upload = st.form_submit_button("Index document")
    if upload:
        if file is None:
            st.error("Choose a document to index.")
        else:
            with st.spinner("Indexing document…"):
                result = submit("/documents", files={"file": (file.name, file.getvalue(), file.type)})
            if result is not None:
                st.success(f"Document indexed. Passages: {result['chunk_count']}.")
                st.text(result["filename"])

    st.subheader("Ask a question")
    with st.form("query"):
        question = st.text_area("Question", max_chars=2000)
        ask = st.form_submit_button("Find answer")
    if ask:
        st.session_state.answer = None
        if not question.strip():
            st.error("Enter a question.")
        else:
            with st.spinner("Searching indexed documents…"):
                st.session_state.answer = submit("/query", json={"question": question})
    answer = st.session_state.get("answer")
    if answer is None:
        return
    if answer["status"] == "insufficient_evidence":
        st.info(answer["answer"])
        return
    st.subheader("Clarification needed" if answer["status"] == "clarification_required" else "Answer")
    st.text(answer["answer"])
    st.subheader("Sources")
    for citation in answer["citations"]:
        if "page" in citation:
            locator = f"page {citation['page']}"
        else:
            locator = f"lines {citation['line_start']}–{citation['line_end']}"
        st.text(f"{citation['filename']}, {locator}")
        st.text(citation["excerpt"])


if __name__ == "__main__":
    main()
