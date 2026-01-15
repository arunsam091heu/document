
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import StreamingResponse, JSONResponse
import os, uuid, numpy as np, faiss
from pypdf import PdfReader
from openai import AzureOpenAI

app = FastAPI()

client = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_KEY"),
    api_version="2024-02-01",
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT")
)

index = faiss.IndexFlatL2(3072)
metadata = []
history = {}

def extract_pdf(file):
    reader = PdfReader(file)
    return "\n".join(p.extract_text() for p in reader.pages)

def chunk(text, size=800, overlap=100):
    w, out, i = text.split(), [], 0
    while i < len(w):
        out.append(" ".join(w[i:i+size]))
        i += size - overlap
    return out

def embed(txt):
    r = client.embeddings.create(
        model="text-embedding-3-large",
        input=txt
    )
    return np.array([e.embedding for e in r.data]).astype("float32")

@app.post("/upload-pdf")
async def upload_pdf(file: UploadFile = File(...)):
    doc = str(uuid.uuid4())
    text = extract_pdf(file.file)
    ch = chunk(text)
    vecs = embed(ch)
    index.add(vecs)
    for c in ch:
        metadata.append({"doc":doc,"text":c})
    return {"doc_id":doc, "chunks":len(ch)}

@app.post("/compare-docs")
async def compare_docs(doc_ids: list[str]):
    texts = [m["text"] for m in metadata if m["doc"] in doc_ids][:20]
    prompt = "Compare documents:\n" + "\n".join(texts)
    r = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role":"user","content":prompt}]
    )
    return {"comparison":r.choices[0].message.content}

@app.post("/chat-stream")
async def chat_stream(data: dict):
    session = data["session_id"]
    msg = data["message"]
    q = embed([msg])
    _, idx = index.search(q, 5)
    ctx = "\n".join(metadata[i]["text"] for i in idx[0])

    if session not in history:
        history[session] = []

    def stream():
        r = client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role":"user","content":ctx + "\n" + msg}],
            stream=True
        )
        answer = ""
        for c in r:
            if c.choices[0].delta.content:
                token = c.choices[0].delta.content
                answer += token
                yield token
        history[session].append({"user":msg,"assistant":answer})

    return StreamingResponse(stream(), media_type="text/plain")

@app.post("/summarize-history")
async def summarize_history(session_id: str):
    convo = history.get(session_id, [])
    text = "\n".join(str(m) for m in convo)
    r = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role":"user","content":"Summarize this chat:\n"+text}]
    )
    return {"summary":r.choices[0].message.content}
