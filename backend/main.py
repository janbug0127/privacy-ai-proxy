import asyncio
import io
from fastapi import FastAPI, Depends, UploadFile, File
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session
from pypdf import PdfReader

# 1. CHANGE THIS: Import the Groq connector instead of Ollama
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from privacy import mask_pii, unmask_text
from database import init_db, get_db, ChatMessage
import vector_store


import io
from pypdf import PdfReader
from fastapi import FastAPI, Depends, UploadFile, File

app = FastAPI(title="Private AI Core Gateway & RAG Engine")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()

llm = ChatGroq(
    model="llama-3.1-8b-instant",
    temperature=0.2,
    # Note: Groq handles max context dynamically up to its model limits
)

class ChatRequest(BaseModel):
    prompt: str
    session_id: str = "default_session"

@app.post("/api/upload")
async def handle_document_upload(file: UploadFile = File(...)):
    """
    Enhanced endpoint accepting both plain text (.txt) and PDF documents
    to extract, chunk, and embed them completely locally into ChromaDB.
    """
    try:
        filename = file.filename.lower()
        contents = await file.read()
        extracted_text = ""

        # 1. Handle PDF Processing
        if filename.endswith(".pdf"):
            # Wrap binary byte stream into an in-memory file-like object
            pdf_stream = io.BytesIO(contents)
            reader = PdfReader(pdf_stream)
            
            # Loop through all pages and extract text structural layers
            text_pages = []
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text_pages.append(page_text)
            
            extracted_text = "\n".join(text_pages)
            
            if not extracted_text.strip():
                return {"status": "error", "detail": "The uploaded PDF has no extractable text layer (it might be a raw image scan)."}

        # 2. Handle Plain Text Processing
        elif filename.endswith(".txt"):
            extracted_text = contents.decode("utf-8", errors="ignore")
            
        else:
            return {"status": "error", "detail": "Unsupported file format. Please upload a .txt or .pdf file."}

        # 3. Pass the unified text contents into your ChromaDB Local Vector Store
        total_chunks = vector_store.index_document(file.filename, extracted_text)
        
        return {
            "status": "success", 
            "filename": file.filename, 
            "chunks_indexed": total_chunks,
            "format": "PDF" if filename.endswith(".pdf") else "TXT"
        }
        
    except Exception as e:
        return {"status": "error", "detail": f"Parsing failure: {str(e)}"}

async def stream_tokens(prompt: str, session_id: str, db: Session):
    try:
        # 1. RETRIEVAL STEP: Look up any relevant context chunks from ChromaDB
        document_context = vector_store.query_relevant_context(prompt, n_results=3)
        
        # 2. Fetch the last 5 chat messages from SQLite for short-term memory
        past_records = db.query(ChatMessage)\
            .filter(ChatMessage.session_id == session_id)\
            .order_by(ChatMessage.timestamp.desc())\
            .limit(5)\
            .all()
        past_records.reverse()

        # 3. Formulate our baseline System Prompt, feeding in the injected RAG context safely
        system_instruction = (
            "You are a helpful, secure, local-first AI assistant with advanced document inspection capabilities. "
            "The user's inputs are processed by a privacy proxy. Placeholders like '[REDACTED_EMAIL_X]' are safe.\n\n"
        )
        
        if document_context:
            system_instruction += (
                f"Use the following relevant chunks retrieved from the uploaded documents to answer the user's question. "
                f"If the answer cannot be found in the document context, use your general knowledge but note it down.\n"
                f"=== RETRIEVED DOCUMENT CONTEXT ===\n{document_context}\n==================================\n\n"
            )
            
        system_instruction += "Maintain conversation continuity using the history below."

        formatted_messages = [SystemMessage(content=system_instruction)]

        # 4. Map historical elements into context window
        for record in past_records:
            masked_history_text, _ = mask_pii(record.content)
            if record.role == "user":
                formatted_messages.append(HumanMessage(content=masked_history_text))
            elif record.role == "ai":
                formatted_messages.append(AIMessage(content=masked_history_text))

        # 5. Commit current raw text to SQLite history database
        user_msg = ChatMessage(session_id=session_id, role="user", content=prompt)
        db.add(user_msg)
        db.commit()

        # 6. Mask the current active query and append to pipeline stack
        masked_current_prompt, current_pii_mapping = mask_pii(prompt)
        formatted_messages.append(HumanMessage(content=masked_current_prompt))
        
        print(f"\n=== RAG INGESTION COMPLETED ===")
        if document_context:
            print(f"Injected Semantic Text Segments: Found matching records in ChromaDB.")
        print(f"Payload Processed Safely: {masked_current_prompt.strip()}\n")

        full_ai_response = ""

        # 7. Execute chunk text generation loop
        async for chunk in llm.astream(formatted_messages):
            token = chunk.content
            if token:
                processed_token = unmask_text(token, current_pii_mapping)
                full_ai_response += processed_token
                yield processed_token
                await asyncio.sleep(0.01)
        
        # 8. Save finalized response to chat database
        ai_msg = ChatMessage(session_id=session_id, role="ai", content=full_ai_response)
        db.add(ai_msg)
        db.commit()
                
    except Exception as e:
        yield f"\n[Backend Error]: {str(e)}"

@app.post("/api/stream")
async def handle_chat_stream(request: ChatRequest, db: Session = Depends(get_db)):
    return StreamingResponse(
        stream_tokens(request.prompt, request.session_id, db), 
        media_type="text/plain"
    )

@app.get("/api/history")
async def get_chat_history(session_id: str = "default_session", db: Session = Depends(get_db)):
    messages = db.query(ChatMessage).filter(ChatMessage.session_id == session_id).order_by(ChatMessage.timestamp.asc()).all()
    return [{"role": msg.role, "text": msg.content} for msg in messages]