import streamlit as st
import requests
from streamlit_mic_recorder import mic_recorder

st.set_page_config(page_title="PDF Chatbot", layout="wide")
st.title("💬 Chat with your PDFs")

if "messages" not in st.session_state:
    st.session_state.messages = []

# =========================
# CHAT HISTORY
# =========================
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])

# =========================
# INPUT ROW (TEXT + MIC SIDE BY SIDE)
# =========================
col1, col2 = st.columns([8, 1])

with col1:
    text_input = st.chat_input("Ask something...")

with col2:
    audio = mic_recorder(
        start_prompt="🎤",
        stop_prompt="⏹️",
        key="recorder",
        use_container_width=True
    )

voice_text = None

# =========================
# SPEECH TO TEXT
# =========================
if audio:
    import whisper
    import tempfile

    model = whisper.load_model("base")

    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
        tmp.write(audio["bytes"])
        tmp_path = tmp.name

    result = model.transcribe(tmp_path)
    voice_text = result["text"]

    st.toast(f"🗣️ {voice_text}")

# =========================
# FINAL INPUT
# =========================
user_input = text_input if text_input else voice_text

if user_input:
    # USER
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.write(user_input)

    # BACKEND CALL
    res = requests.post(
        "http://127.0.0.1:8000/chat",
        json={"question": user_input}
    ).json()

    answer = res["answer"]

    # BOT
    with st.chat_message("assistant"):
        st.write(answer)

        if "sources" in res:
            st.caption(f"📚 Source: {', '.join(res['sources'])}")

        if "context" in res:
            with st.expander("🔍 Context"):
                for c in res["context"]:
                    st.write(c)

    st.session_state.messages.append({"role": "assistant", "content": answer})