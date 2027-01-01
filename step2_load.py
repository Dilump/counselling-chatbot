from pathlib import Path
from university import DEFAULT, SHARED

def load_document(path):
    # Split into: nothing, the details block, the main text
    _, header, text = path.read_text(encoding="utf-8").split("---", 2)

    doc = {"file": path.name, "text": text.strip()}
    for line in header.strip().splitlines():
        key, value = line.split(":", 1)   # split at the first colon only
        doc[key.strip()] = value.strip()
    # Older files have no university line: official pages are KDU, advice is shared
    doc.setdefault("university", DEFAULT if doc["type"] == "institutional" else SHARED)
    return doc

def load_documents():
    return [load_document(path) for path in sorted(Path("kb").glob("*.md"))]

if __name__ == "__main__":
    for doc in load_documents():
        print(f"{doc['file']:26} {doc['type']:14} {doc['university']:12} {len(doc['text'].split())} words")
