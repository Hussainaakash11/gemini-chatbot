# Gemini Chatbot with Persistent Context

A **minimal, elegant chatbot interface** built with **Streamlit** and **Google Gemini**. This chatbot supports **multiple conversation threads**, **streaming responses**, **persistent conversation history**, and **user context storage** using **SQLite**. It can remember user facts (like names) and past conversations for more personalized interactions.

---

## Features

* **Multiple Conversations**: Switch between threads or start new chats.
* **Persistent Context**: User facts (like names) and conversation history are saved in SQLite.(Worling on it).
* **Streaming Responses**: Assistant responses appear in real-time as they are generated.
* **Minimal Black & White UI**: Elegant chat bubbles with clear distinction between user and assistant messages.
* **Gemini Integration**: Supports `gemini-1.5-flash` and `gemini-1.5-pro` models.
* **Auto User Fact Detection**: Can detect and remember user name automatically.
* **Thread Titles**: Auto-generate conversation titles based on first user message.

---

## Folder Structure

```
.
├── app.py                 # Streamlit frontend
├── backend.py             # Backend for context, database, and Gemini API
├── chat_history.db        # SQLite database for messages and user facts
├── README.md
```

---

## Installation

1. **Clone the repository**

```bash
git clone https://github.com/yourusername/gemini-chatbot.git
cd gemini-chatbot
```

2. **Create and activate a virtual environment (optional but recommended)**

```bash
python -m venv venv
source venv/bin/activate   # Linux/macOS
venv\Scripts\activate      # Windows
```

3. **Install dependencies**

```bash
pip install -r requirements.txt
```

**Suggested `requirements.txt`:**

```
streamlit
langchain
langchain-google-genai
```

4. **Set Google API Key (optional environment variable)**

```bash
export GOOGLE_API_KEY="YOUR_GOOGLE_API_KEY"  # Linux/macOS
set GOOGLE_API_KEY="YOUR_GOOGLE_API_KEY"     # Windows
```

---

## Usage

1. **Run Streamlit App**

```bash
streamlit run app.py
```

2. **Open the app** in your browser (usually `http://localhost:8501`).

3. **Enter your Google API key** in the sidebar to start chatting.

4. **Start a new chat** or select an existing thread from the sidebar.

5. **Chat with Gemini**: Type your message in the input box, and the assistant will respond with streaming output.

---

## How It Works

* **Backend (`backend.py`)** handles:

  * SQLite storage for conversations, messages, and user facts.
  * Fact extraction (e.g., "my name is …") and saving.
  * Preparing history and facts as input for the Gemini LLM.
  * Streaming responses to the frontend.

* **Frontend (`app.py`)** handles:

  * UI rendering with Streamlit.
  * Sidebar for threads, API key, and model selection.
  * Chat input and streaming output display.
  * Automatic conversation title updates based on first user message.

---

## Example Interaction

* User: "Hi, my name is Aakash."
* Assistant: "Hello Aakash! How can I help you today?"
* User: "Summarize LangChain in 3 bullets."
* Assistant: "1. LangChain helps manage LLMs in chains. 2. Supports memory and context. 3. Facilitates integrations like chatbots and agents."

> Even if you restart the app, Gemini remembers your name and previous threads.

---

## License


---
# gemini-chatbot
# gemini-chatbot
# gemini-chatbot
