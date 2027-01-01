import sys
import chromadb
import ollama
from university import SHARED, current

TOP_K = 3   # how many chunks to return

def retrieve(question, top_k=TOP_K):
    result = ollama.embed(
        model="nomic-embed-text",
        input=f"search_query: {question}",
    )
    collection = chromadb.PersistentClient("index").get_collection("knowledge_base")
    found = collection.query(
        query_embeddings=[list(result.embeddings[0])],
        n_results=top_k,
        # Search only shared advice and the chosen university's own pages
        where={"university": {"$in": [SHARED, current.get()]}},
    )

    hits = []
    for text, details, distance in zip(
        found["documents"][0], found["metadatas"][0], found["distances"][0]
    ):
        # Chroma returns distance (0 = same), so turn it into similarity (1 = same)
        hits.append({"text": text, "similarity": 1 - distance, **details})
    return hits

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "My mind goes blank in exams"
    print("Question:", question)
    for hit in retrieve(question):
        print(f"\n{hit['similarity']:.3f}  {hit['file']}  ({hit['type']})")
        print("   ", hit["text"][:150], "...")
