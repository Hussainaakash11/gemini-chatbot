# ************************************** app.py **************************************
"""
Gemini Chatbot with Streamlit
- Multiple conversations (thread-based)
- Google Gemini API integration
- True streaming
- SQLite persistence for history and user facts
- Black & White minimal UI
"""

import streamlit as st
import uuid
import os
import sqlite3
from datetime import datetime
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.messages import HumanMessage, AIMessage

# ************************************ Utilities *************************************

DB_PATH = "chat_history.db"

def generate_thread_id():
    return str(uuid.uuid4())

def init_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id TEXT PRIMARY KEY,
            title TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id TEXT PRIMARY KEY,
            conversation_id TEXT,
            role TEXT CHECK(role IN ('user','assistant')),
            content TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(conversation_id) REFERENCES conversations(id)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS user_facts (
            conversation_id TEXT,
            key TEXT,
            value TEXT,
            PRIMARY KEY(conversation_id, key)
        )
    """)
    conn.commit()
    return conn

CONN = init_db()

def ensure_conversation(thread_id: str, title: str | None = None):
    cur = CONN.cursor()
    cur.execute("SELECT 1 FROM conversations WHERE id = ?", (thread_id,))
    exists = cur.fetchone() is not None
    if not exists:
        cur.execute(
            "INSERT INTO conversations(id, title, created_at) VALUES (?, ?, ?)",
            (thread_id, title or f"Chat {thread_id[:8]}", datetime.utcnow()),
        )
        CONN.commit()

def list_threads():
    cur = CONN.cursor()
    cur.execute("""
        SELECT id, COALESCE(title, 'Untitled'), created_at
        FROM conversations
        ORDER BY created_at DESC
    """)
    return cur.fetchall()

def load_messages(thread_id: str):
    cur = CONN.cursor()
    cur.execute("""
        SELECT role, content
        FROM messages
        WHERE conversation_id = ?
        ORDER BY created_at ASC, rowid ASC
    """, (thread_id,))
    rows = cur.fetchall()
    return [{"role": r, "content": c} for (r, c) in rows]

def save_message(thread_id: str, role: str, content: str):
    cur = CONN.cursor()
    cur.execute(
        "INSERT INTO messages(id, conversation_id, role, content, created_at) VALUES (?, ?, ?, ?, ?)",
        (str(uuid.uuid4()), thread_id, role, content, datetime.utcnow()),
    )
    CONN.commit()

def save_fact(thread_id: str, key: str, value: str):
    cur = CONN.cursor()
    cur.execute("""
        INSERT OR REPLACE INTO user_facts(conversation_id, key, value)
        VALUES (?, ?, ?)
    """, (thread_id, key, value))
    CONN.commit()

def load_facts(thread_id: str):
    cur = CONN.cursor()
    cur.execute("""
        SELECT key, value
        FROM user_facts
        WHERE conversation_id = ?
    """, (thread_id,))
    return [{"key": k, "value": v} for k, v in cur.fetchall()]

def reset_chat():
    thread_id = generate_thread_id()
    st.session_state['thread_id'] = thread_id
    ensure_conversation(thread_id)

def set_title_if_empty(thread_id: str, first_user_text: str):
    cur = CONN.cursor()
    cur.execute("SELECT title FROM conversations WHERE id = ?", (thread_id,))
    row = cur.fetchone()
    if row and (row[0] is None or row[0].startswith("Chat ")):
        title = (first_user_text.strip().splitlines()[0])[:60] or f"Chat {thread_id[:8]}"
        cur.execute("UPDATE conversations SET title = ? WHERE id = ?", (title, thread_id))
        CONN.commit()

# ************************************ Session Setup *********************************

if 'thread_id' not in st.session_state:
    st.session_state['thread_id'] = generate_thread_id()

if "google_api_key" not in st.session_state:
    st.session_state["google_api_key"] = os.environ.get("GOOGLE_API_KEY", "")

ensure_conversation(st.session_state['thread_id'])
thread_id = st.session_state['thread_id']

# ************************************* Sidebar UI ***********************************

st.sidebar.title("⚡ Gemini Chatbot")

api_key_input = st.sidebar.text_input(
    "🔑 Enter Google API Key",
    type="password",
    value=st.session_state["google_api_key"]
)
if api_key_input:
    st.session_state["google_api_key"] = api_key_input
    st.sidebar.success("API Key saved!")

model_name = st.sidebar.selectbox(
    "🤖 Select Gemini Model",
    ["gemini-1.5-flash", "gemini-1.5-pro"],
    index=0
)

if st.sidebar.button("➕ New Chat"):
    reset_chat()

st.sidebar.subheader("💬 My Conversations")
for tid, title, _ in list_threads():
    label = f"{title} · {tid[:8]}"
    if st.sidebar.button(label, key=f"thread-{tid}"):
        st.session_state['thread_id'] = tid
        thread_id = tid

# ************************************ Chat Engine ***********************************

@st.cache_resource(show_spinner=False)
def get_chain(api_key: str, model_name: str):
    if not api_key:
        return None

    llm = ChatGoogleGenerativeAI(
        model=model_name,
        google_api_key=api_key,
        temperature=0.7,
    )

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "You are a helpful assistant. Remember user-provided facts and previous conversation context. "
         "Keep responses concise and clear."),
        ("user", "{question}")
    ])

    return prompt | llm | StrOutputParser()

chain = get_chain(st.session_state["google_api_key"], model_name)

# *************************************** Main UI ************************************

st.markdown("""
    <style>
        .stApp { background-color: black; color: white; }
        .stChatMessage { border-radius: 10px; padding: 8px 12px; margin-bottom: 8px; }
        .stChatMessage.user { background-color: #1a1a1a; color: white; }
        .stChatMessage.assistant { background-color: white; color: black; }
    </style>
""", unsafe_allow_html=True)

st.title("🤖 Gemini Chatbot")
st.markdown("Minimal, elegant chat interface with Google Gemini and persistent history.")

if not chain:
    st.warning("👆 Please enter your **Google API key** in the sidebar to start chatting!")
    st.markdown("[Get your API key from Google AI Studio](https://ai.google.dev/)")
else:
    # Show chat history
    history = load_messages(thread_id)
    for msg in history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Chat input
    if question := st.chat_input("💬 Type your message here..."):
        save_message(thread_id, "user", question)
        set_title_if_empty(thread_id, question)

        # Auto-store name if user introduces themselves
        if "my name is" in question.lower():
            parts = question.lower().split("my name is")
            if len(parts) > 1:
                name = parts[1].strip().split()[0].capitalize()
                save_fact(thread_id, "user_name", name)

        with st.chat_message("user"):
            st.markdown(question)

        # Build full input with persistent facts
        llm_input = []
        for fact in load_facts(thread_id):
            llm_input.append(HumanMessage(content=f"Remember: {fact['key']} is {fact['value']}."))
        for msg in load_messages(thread_id):
            if msg["role"] == "user":
                llm_input.append(HumanMessage(content=msg["content"]))
            else:
                llm_input.append(AIMessage(content=msg["content"]))

        # Stream assistant response
        with st.chat_message("assistant"):
            try:
                placeholder = st.empty()
                streamed_text = ""
                for chunk in chain.stream({"question": question, "history": llm_input}):
                    streamed_text += chunk
                    placeholder.markdown(streamed_text)
                save_message(thread_id, "assistant", streamed_text)
            except Exception as e:
                st.error(f"Error: {str(e)}")

# **************************************** Examples **********************************
st.markdown("---")
st.markdown("### 💡 Try these examples:")
col1, col2 = st.columns(2)
with col1:
    st.markdown("- Summarize: *Explain LangChain in 3 bullets*")
    st.markdown("- Compare: *Flash vs Pro for coding tasks*")
with col2:
    st.markdown("- Guide: *Roadmap to learn Python for data analysis*")
    st.markdown("- Create: *Write a short poem about AI in haiku form*")

st.markdown("---")
st.markdown("Built with LangChain & Google Gemini 🔷")
# ************************************ End of app.py *********************************
