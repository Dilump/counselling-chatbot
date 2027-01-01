import chromadb
import ollama
from step2_load import load_documents

CHUNK_SIZE = 80   # words in each chunk
OVERLAP = 20      # words shared with the next chunk

def split_into_chunks(text):
    words = text.split()
    chunks = []
    start = 0
    while True:
        chunks.append(" ".join(words[start:start + CHUNK_SIZE]))
        if start + CHUNK_SIZE >= len(words):
            return chunks
        start += CHUNK_SIZE - OVERLAP

def build_index():
    ids, texts, vectors, details = [], [], [], []
    for doc in load_documents():
        chunks = split_into_chunks(doc["text"])
        for i, chunk in enumerate(chunks):
            result = ollama.embed(
                model="nomic-embed-text",
                input=f"search_document: {doc['title']}. {chunk}",
            )
            ids.append(f"{doc['file']}#{i}")
            texts.append(chunk)
            vectors.append(list(result.embeddings[0]))
            details.append({"file": doc["file"], "title": doc["title"], "type": doc["type"],
                            "source": doc["source"], "university": doc["university"],
                            "concerns": doc.get("concerns", "")})
        print(f"{doc['file']:26} {len(chunks)} chunks")

    # Replace the old index only after every chunk is ready
    db = chromadb.PersistentClient("index")
    if "knowledge_base" in [c.name for c in db.list_collections()]:
        db.delete_collection("knowledge_base")
    collection = db.create_collection(
        "knowledge_base", configuration={"hnsw": {"space": "cosine"}}
    )
    collection.add(ids=ids, documents=texts, embeddings=vectors, metadatas=details)
    print("Total chunks in index:", collection.count())
    print("Numbers per embedding:", len(vectors[0]))
    return collection.count()

if __name__ == "__main__":
    build_index()
