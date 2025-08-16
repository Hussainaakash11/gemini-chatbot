# *************************************** backend.py ***************************************
from typing import TypedDict, Annotated, Optional, Iterable
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.sqlite import SqliteSaver

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_google_genai import ChatGoogleGenerativeAI

import os
import sqlite3
import uuid
from datetime import datetime

# ------------------------------------------------------------------------------------------
# Chat State
# ------------------------------------------------------------------------------------------
class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]

# ------------------------------------------------------------------------------------------
# SQLite connection for LangGraph checkpointing
# ------------------------------------------------------------------------------------------
conn = sqlite3.connect(database="chatbot.db", check_same_thread=False)
checkpointer = SqliteSaver(conn=conn)

# ------------------------------------------------------------------------------------------
# LLM Factory (Gemini)
# ------------------------------------------------------------------------------------------
def _make_llm(google_api_key: str, model: str = "gemini-1.5-flash") -> ChatGoogleGenerativeAI:
    if not google_api_key:
        raise ValueError("⚠️ Google API key not provided. Set it via config or env.")

    return ChatGoogleGenerativeAI(
        model=model,
        google_api_key=google_api_key,
        temperature=0.7,
    )

# ------------------------------------------------------------------------------------------
# Chat Node
# ------------------------------------------------------------------------------------------
def chat_node(state: ChatState, config: Optional[dict] = None):
    """
    Receives accumulated messages and calls Gemini to generate the next assistant response.
    Preserves LangGraph state and supports full conversation context.
    """
    messages = state["messages"]

    google_api_key = None
    model_name = "gemini-1.5-flash"
    thread_id = None

    if config and "configurable" in config:
        cfg = config["configurable"]
        google_api_key = cfg.get("google_api_key") or os.environ.get("GOOGLE_API_KEY")
        model_name = cfg.get("model_name", model_name)
        thread_id = cfg.get("thread_id")

    if not google_api_key:
        raise ValueError("⚠️ Google API key not provided.")

    llm = _make_llm(google_api_key=google_api_key, model=model_name)

    # Load persistent facts for the thread
    persistent_messages = []
    if thread_id:
        facts = load_facts(thread_id)
        for fact in facts:
            persistent_messages.append(HumanMessage(content=f"Remember: {fact['key']} is {fact['value']}."))

    # Full context: facts + previous messages
    llm_input = persistent_messages + messages

    response = llm.invoke(llm_input)

    return {"messages": [response]}

# ------------------------------------------------------------------------------------------
# Streaming helper
# ------------------------------------------------------------------------------------------
def stream_llm_chunks(
    messages: Iterable[BaseMessage],
    *,
    google_api_key: Optional[str] = None,
    model_name: str = "gemini-1.5-flash",
) -> Iterable[str]:
    api_key = google_api_key or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError("⚠️ Google API key not provided.")

    llm = _make_llm(google_api_key=api_key, model=model_name)

    for chunk in llm.stream(messages):
        text = getattr(chunk, "content", None)
        if text:
            yield text

# ------------------------------------------------------------------------------------------
# Graph Definition
# ------------------------------------------------------------------------------------------
graph = StateGraph(ChatState)
graph.add_node("chat_node", chat_node)
graph.add_edge(START, "chat_node")
graph.add_edge("chat_node", END)

chatbot = graph.compile(checkpointer=checkpointer)

# ------------------------------------------------------------------------------------------
# Utilities for threads and message storage
# ------------------------------------------------------------------------------------------
def retrieve_all_threads() -> list[str]:
    all_threads = set()
    for checkpoint in checkpointer.list(None):
        tid = checkpoint.config.get("configurable", {}).get("thread_id")
        if tid:
            all_threads.add(tid)
    return list(all_threads)

# ------------------------------------------------------------------------------------------
# Message DB for frontend
# ------------------------------------------------------------------------------------------
DB_PATH = "chat_history.db"

def init_db():
    conn_app = sqlite3.connect(DB_PATH, check_same_thread=False)
    cur = conn_app.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id TEXT PRIMARY KEY,
            conversation_id TEXT,
            role TEXT CHECK(role IN ('user','assistant')),
            content TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS user_facts (
            thread_id TEXT,
            key TEXT,
            value TEXT,
            PRIMARY KEY(thread_id, key)
        )
    """)
    conn_app.commit()
    return conn_app

init_db()

def save_message(thread_id: str, role: str, content: str):
    conn_app = sqlite3.connect(DB_PATH, check_same_thread=False)
    cur = conn_app.cursor()
    cur.execute(
        "INSERT INTO messages(id, conversation_id, role, content, created_at) VALUES (?, ?, ?, ?, ?)",
        (str(uuid.uuid4()), thread_id, role, content, datetime.utcnow())
    )
    conn_app.commit()
    conn_app.close()

def load_messages(thread_id: str) -> list[dict]:
    conn_app = sqlite3.connect(DB_PATH, check_same_thread=False)
    cur = conn_app.cursor()
    cur.execute("""
        SELECT role, content
        FROM messages
        WHERE conversation_id = ?
        ORDER BY created_at ASC, rowid ASC
    """, (thread_id,))
    rows = cur.fetchall()
    conn_app.close()
    return [{"role": r, "content": c} for (r, c) in rows]

def save_fact(thread_id: str, key: str, value: str):
    conn_app = sqlite3.connect(DB_PATH, check_same_thread=False)
    cur = conn_app.cursor()
    cur.execute("""
        INSERT OR REPLACE INTO user_facts(thread_id, key, value) VALUES (?, ?, ?)
    """, (thread_id, key, value))
    conn_app.commit()
    conn_app.close()

def load_facts(thread_id: str) -> list[dict]:
    conn_app = sqlite3.connect(DB_PATH, check_same_thread=False)
    cur = conn_app.cursor()
    cur.execute("SELECT key, value FROM user_facts WHERE thread_id = ?", (thread_id,))
    rows = cur.fetchall()
    conn_app.close()
    return [{"key": k, "value": v} for (k, v) in rows]

# ************************************* End of backend.py ************************************
