"""Streamlit client for the DocuMind API."""
import os
from hashlib import sha256
import re

import httpx
import streamlit as st


API_URL = os.getenv("DOCUMIND_API_URL", "http://127.0.0.1:8000").rstrip("/")


def submit(path: str, **kwargs) -> dict | None:
    try:
        response = httpx.request(kwargs.pop("method", "POST"), API_URL + path, timeout=90, **kwargs)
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
    space = st.sidebar.text_input("Workspace ID").strip()
    token = st.sidebar.text_input("Workspace token", type="password")
    identity = (space, sha256(token.encode()).hexdigest())
    if identity != st.session_state.get("identity"):
        st.session_state.identity = identity
        st.session_state.answer = None
    prefix, headers, filters = "", {}, {}
    if space or token:
        if not re.fullmatch("[a-f0-9]{32}", space) or not token:
            st.info("Enter both the workspace ID and token.")
            return
        prefix = "/workspaces/" + space
        headers = {"Authorization": "Bearer " + token}
        rows = submit(prefix + "/documents", method="GET", headers=headers)
        if rows is None:
            return
        if rows:
            st.dataframe(rows)
        active = {r["document_id"]: r["filename"] for r in rows if r["status"] == "active"}
        target = st.selectbox("Upload destination", [None, *active],
                              format_func=lambda k: active[k] + " · " + k[:8] if k else "New document")
        if target and st.button("Delete selected document"):
            if submit(prefix + "/documents/" + target, method="DELETE", headers=headers):
                st.session_state.answer = None
                st.rerun()
        department = st.text_input("Upload department", "General")
        kind = st.text_input("Document type", "Guide")
        for field in ("department", "document_type", "version"):
            value = st.sidebar.text_input("Filter by " + field.replace("_", " "))
            if value:
                filters[field] = value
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
                if space:
                    params = dict(filename=file.name, department=department, document_type=kind)
                    if target:
                        params["document_id"] = target
                    result = submit(prefix + "/documents", headers=headers, params=params, content=file.getvalue())
                    if result:
                        st.session_state.answer = None
                        st.rerun()
                else:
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
                st.session_state.answer = submit(prefix + "/query", headers=headers,
                                                 json={"question": question, **filters})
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
