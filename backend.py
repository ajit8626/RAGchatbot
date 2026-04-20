import os
import datetime
import requests

from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from langchain_community.document_loaders import PyPDFLoader
from langchain_community.vectorstores import FAISS
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings

# ============================
# 🧠 LOAD LLAMA
# ============================
try:
    from llama_cpp import Llama

    llm = Llama(
        model_path="models/llama-2-7b-chat.gguf",  # update if needed
        n_ctx=2048
    )
    print("🧠 LLaMA loaded")
except Exception as e:
    print("⚠️ LLaMA not loaded:", e)
    llm = None

# ============================
# 🚀 APP SETUP
# ============================
app = FastAPI()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FOLDER = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_FOLDER, exist_ok=True)

# ============================
# 🌐 CORS
# ============================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================
# ⚡ EMBEDDINGS
# ============================
embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/all-MiniLM-L6-v2"
)

vectorstore = None


# ============================
# 🔁 BUILD VECTOR DB
# ============================
def rebuild_index():
    global vectorstore

    documents = []

    for file in os.listdir(DATA_FOLDER):
        if file.endswith(".pdf"):
            loader = PyPDFLoader(os.path.join(DATA_FOLDER, file))
            docs = loader.load()

            for d in docs:
                d.metadata["source"] = file

            documents.extend(docs)

    if not documents:
        vectorstore = None
        print("❌ No PDFs found")
        return

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200
    )

    split_docs = []
    for doc in documents:
        chunks = splitter.split_documents([doc])
        for chunk in chunks:
            chunk.metadata = doc.metadata  # preserve source
            split_docs.append(chunk)

    vectorstore = FAISS.from_documents(split_docs, embeddings)
    print(f"✅ Vector DB ready with {len(split_docs)} chunks")


rebuild_index()


# ============================
# 📄 LIST PDFs
# ============================
@app.get("/list-pdfs")
def list_pdfs():
    return {"files": [f for f in os.listdir(DATA_FOLDER) if f.endswith(".pdf")]}


# ============================
# ⬆️ UPLOAD
# ============================
@app.post("/upload-pdf")
async def upload_pdf(file: UploadFile = File(...)):
    path = os.path.join(DATA_FOLDER, file.filename)

    with open(path, "wb") as f:
        f.write(await file.read())

    rebuild_index()
    return {"message": "Uploaded & indexed"}


# ============================
# ❌ DELETE
# ============================
@app.delete("/delete-pdf/{filename}")
def delete_pdf(filename: str):
    path = os.path.join(DATA_FOLDER, filename)

    if os.path.exists(path):
        os.remove(path)
        rebuild_index()
        return {"message": "Deleted"}

    return {"error": "File not found"}


# ============================
# 🧠 HELPERS
# ============================
def is_weak(answer: str):
    weak = ["i don't know", "no information"]
    return any(w in answer.lower() for w in weak)


# ============================
# 🧠 INTENT CLASSIFIER
# ============================
def classify_intent(question: str):
    if not llm:
        return "general"

    try:
        prompt = f"""
Classify the user question into one of these categories:
- system (time, date)
- chat (greetings, casual talk)
- pdf (questions related to documents)
- general (general knowledge)

Only return ONE word.

Question: {question}
Answer:
"""
        out = llm(prompt, max_tokens=10)
        intent = out["choices"][0]["text"].strip().lower()

        print("🧠 Intent:", intent)

        if intent in ["system", "chat", "pdf", "general"]:
            return intent

    except Exception as e:
        print("Intent error:", e)

    return "general"


# ============================
# 💬 CHAT
# ============================
class Query(BaseModel):
    question: str


@app.post("/chat")
def chat(query: Query):
    question = query.question.lower()

    print("\n🟡 Question:", question)

    intent = classify_intent(question)

    # ============================
    # 🟢 SYSTEM
    # ============================
    if intent == "system":
        if "time" in question:
            return {
                "answer": datetime.datetime.now().strftime("%H:%M:%S"),
                "source": "system",
                "confidence": "high"
            }

        if "date" in question or "day" in question:
            return {
                "answer": datetime.datetime.now().strftime("%A, %d %B %Y"),
                "source": "system",
                "confidence": "high"
            }

    # ============================
    # 🟢 CHAT
    # ============================
    if intent == "chat":
        return {
            "answer": "I'm doing well 🙂 How can I help you?",
            "source": "chat",
            "confidence": "high"
        }

    # ============================
    # 🔵 PDF (RAG + LLaMA)
    # ============================
    if intent == "pdf" and vectorstore:
        results = vectorstore.similarity_search_with_score(question, k=3)

        if results:
            best_score = results[0][1]
            print("📊 Score:", best_score)

            if best_score < 0.7:
                docs = [doc for doc, _ in results]

                context = "\n\n".join([d.page_content for d in docs])[:2000]
                sources = list(set([d.metadata.get("source", "unknown") for d in docs]))

                if llm:
                    prompt = f"""
Use the context to answer clearly and simply.
Do NOT copy text.

Context:
{context}

Question:
{question}

Answer:
"""
                    out = llm(prompt, max_tokens=200)
                    answer = out["choices"][0]["text"].strip()

                    print("🧠 LLaMA (PDF):", answer)

                    if answer and not is_weak(answer):
                        return {
                            "answer": answer,
                            "source": f"PDF (via LLaMA) → {', '.join(sources)}",
                            "confidence": "high"
                        }

                return {
                    "answer": context,
                    "source": f"PDF (raw) → {', '.join(sources)}",
                    "confidence": "medium"
                }

    # ============================
    # 🧠 GENERAL LLaMA
    # ============================
    if llm:
        try:
            prompt = f"""
You are a helpful assistant.

Answer clearly and naturally.

Question: {question}
Answer:
"""
            out = llm(prompt, max_tokens=200)
            answer = out["choices"][0]["text"].strip()

            print("🧠 LLaMA (General):", answer)

            if answer and not is_weak(answer):
                return {
                    "answer": answer,
                    "source": "LLaMA",
                    "confidence": "medium"
                }

        except Exception as e:
            print("❌ LLaMA error:", e)

    # ============================
    # 🌐 INTERNET
    # ============================
    try:
        res = requests.get(
            "https://api.duckduckgo.com/",
            params={"q": question, "format": "json"}
        ).json()

        if res.get("AbstractText"):
            return {
                "answer": res["AbstractText"],
                "source": "Internet",
                "confidence": "low"
            }
    except Exception as e:
        print("❌ Internet error:", e)

    # ============================
    # ❌ FALLBACK
    # ============================
    return {
        "answer": "I do not know. I am still learning 🙂",
        "source": "none",
        "confidence": "low"
    }