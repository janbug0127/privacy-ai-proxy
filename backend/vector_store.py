import os
import uuid
import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

# 1. Initialize a persistent local ChromaDB database directory
DB_PATH = os.path.join(os.path.dirname(__file__), "chroma_db")
client = chromadb.PersistentClient(path=DB_PATH)

# Using Chroma's default built-in localized lightweight text embedding function
embedding_function = DefaultEmbeddingFunction()
collection = client.get_or_create_collection(
    name="local_documents", 
    embedding_function=embedding_function
)

def chunk_text(text: str, chunk_size: int = 600, chunk_overlap: int = 150) -> list[str]:
    """
    Splits long document text into overlapping segments to retain context boundaries.
    """
    words = text.split()
    chunks = []
    
    # Calculate word intervals roughly mapping to character sizes
    step = chunk_size - chunk_overlap
    for i in range(0, len(words), step):
        chunk = " ".join(words[i:i + chunk_size])
        if chunk.strip():
            chunks.append(chunk)
            
    return chunks

def index_document(filename: str, content: str):
    """
    Chunks text document contents, generates local embeddings, and saves to ChromaDB.
    """
    chunks = chunk_text(content)
    
    documents = []
    metadatas = []
    ids = []
    
    for idx, chunk in enumerate(chunks):
        documents.append(chunk)
        metadatas.append({"source": filename, "chunk_index": idx})
        ids.append(f"{filename}_{idx}_{str(uuid.uuid4())[:8]}")
        
    if documents:
        collection.add(
            documents=documents,
            metadatas=metadatas,
            ids=ids
        )
    return len(documents)

def query_relevant_context(user_query: str, n_results: int = 3) -> str:
    """
    Searches ChromaDB for the top relevant text segments corresponding to a query.
    """
    results = collection.query(
        query_texts=[user_query],
        n_results=n_results
    )
    
    # Extract matching texts and flatten them into a single string context block
    if results and 'documents' in results and results['documents']:
        flattened_docs = results['documents'][0]
        return "\n\n---\n\n".join(flattened_docs)
    
    return ""