import streamlit as st
from pypdf import PdfReader
from docx import Document
from io import BytesIO
from google import genai
from google.genai import errors
import time

MODEL_NAME = "gemini-3.8-flash"
FALLBACK_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-3.7-flash",
]
RETRYABLE_CODES = {429, 500, 503, 504}

def extract_text(uploaded_file):
    extension = uploaded_file.name.rsplit(".", 1)[-1].lower()
    data = uploaded_file.getvalue()

    if extension == "txt":
        return data.decode("utf-8-sig")

    elif extension == "pdf":
        reader = PdfReader(BytesIO(data))
        return "\n".join(
            page.extract_text() or "" for page in reader.pages
        )

    elif extension == "docx":
        doc = Document(BytesIO(data))
        paragraphs = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                paragraphs.append(" | ".join(c.text for c in row.cells))
        return "\n".join(paragraphs)

    raise ValueError("Unsupported file format")

def ask_gemini(api_key: str, prompt: str) -> str:
    client = genai.Client(api_key=api_key)
    last_error = None
    for model in [MODEL_NAME, *FALLBACK_MODELS]:
        for attempt in range(3):
            try:
                response = client.models.generate_content(model=model, contents=prompt)
                return response.text or "The model returned an empty response. Please try again."
            except errors.APIError as exc:
                last_error = exc
                if exc.code not in RETRYABLE_CODES:
                    raise  # e.g. invalid API key: retrying won't help
                if attempt < 2:
                    time.sleep(2 ** attempt)  # wait 1s, 2s, 4s
    raise last_error
st.set_page_config(
    page_title="DocIntel | AI Workspace",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
.stApp {
    background-color: #0b1120;
    color: #e2e8f0;
}

[data-testid="stSidebar"] {
    background-color: #111827;
    border-right: 1px solid #263244;
}

.block-container {
    max-width: 1250px;
    padding-top: 2.5rem;
    padding-bottom: 3rem;
}

.hero {
    background: linear-gradient(120deg, #172554, #12333d);
    border: 1px solid #334b65;
    border-radius: 18px;
    padding: 30px;
    margin-bottom: 26px;
}

.eyebrow {
    color: #67e8f9;
    font-size: 12px;
    letter-spacing: 2px;
    font-weight: 700;
}

.hero h1 {
    color: #f8fafc;
    font-size: 38px;
    margin: 8px 0;
}

.hero p {
    color: #b8c7db;
    font-size: 16px;
    margin: 0;
}

[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 16px;
}

[data-testid="stFileUploader"] {
    background: #172033;
    border-radius: 12px;
    padding: 12px;
}

.stButton button, .stFormSubmitButton button {
    background: #2563eb;
    color: white;
    border: none;
    border-radius: 10px;
    font-weight: 600;
    min-height: 44px;
    width: 100%;
}

.stButton button:hover, .stFormSubmitButton button:hover {
    background: #1d4ed8;
    color: white;
}

.brand {
    font-size: 27px;
    font-weight: 800;
    color: #67e8f9;
}

.muted {
    color: #94a3b8;
    font-size: 14px;
}
</style>
""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown('<div class="brand">DocIntel</div>',
                unsafe_allow_html=True)
    st.caption("AI Document Workspace")
    st.divider()

    st.subheader("Configuration")
    api_key = st.text_input(
        "Gemini API key",
        type="password",
        placeholder="Enter your API key"
    )

    st.divider()
    st.subheader("Workspace guide")
    st.markdown("""
    1. Enter your API key.
    2. Upload a text document.
    3. Ask a question.
    4. Generate your answer.
    """)
    st.caption("Powered by Google Gemini")

st.markdown("""
<div class="hero">
    <div class="eyebrow">AI WORKSPACE</div>
    <h1>Document Intelligence</h1>
    <p>Explore your documents with AI powered question answering.</p>
</div>
""", unsafe_allow_html=True)

left, right = st.columns([1, 2], gap="large")

with left:
    with st.container(border=True):
        st.subheader("01  Document Library")
        st.caption("Upload a text document to begin.")

        uploaded_file = st.file_uploader(
            "Upload a document",
            type=["pdf", "docx", "txt"]
        )

        if uploaded_file:
            st.success("Document uploaded")
            st.write("**File name**")
            st.text(uploaded_file.name)
            st.metric("File size", f"{uploaded_file.size / 1024:.1f} KB")
        else:
            st.info("No document uploaded yet.")

with right:
    with st.container(border=True):
        st.subheader("02  AI Workspace")
        st.caption("Ask a question about your uploaded document.")

        with st.form("question_form"):
            question = st.text_area(
                "Your question",
                placeholder="For example, summarize the key concepts in this document.",
                height=140
            )

            submitted = st.form_submit_button(
                "Generate Answer",
                use_container_width=True
            )

        if submitted:
            if not api_key or uploaded_file is None or not question.strip():
                st.warning("Enter your API key, upload a file and type a question.")
            else:
                try:
                    document = extract_text(uploaded_file)

                    if not document.strip():
                        st.warning("No readable text found in this document.")
                        st.stop()
                    prompt = (
                        "Answer the question using the document. "
                        "If the answer is absent, say so.\n\n"
                        f"Document:\n{document}\n\n"
                        f"Question: {question}"
                    )

                    with st.spinner("Analyzing document..."):
                        answer = ask_gemini(api_key, prompt)

                    st.session_state["answer"] = answer

                except Exception as e:
                    st.error(f"Could not generate answer: {e}")

        if "answer" in st.session_state:
            st.divider()
            st.subheader("03  AI Response")
            st.markdown(st.session_state["answer"])