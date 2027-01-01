"""Manage page: add, edit and remove knowledge base documents, then update the index."""
import re
from datetime import datetime
from pathlib import Path
from threading import Lock
import chromadb
from flask import Blueprint, jsonify, request, send_from_directory
from step2_load import load_document, load_documents
from step3_index import build_index, split_into_chunks
from step6_ontology import concern_names, link_added_documents, ontology_links
from university import DEFAULT, SHARED

KB = Path("kb")
manager = Blueprint("manager", __name__)
lock = Lock()   # one change at a time

def universities():
    names = {doc["university"] for doc in load_documents()} - {SHARED}
    return sorted(names | {DEFAULT})

def find_file(name):
    """Accepts only simple names of files that exist inside kb/"""
    path = KB / name
    return path if re.fullmatch(r"\w+\.md", name) and path.is_file() else None

def clean(value, limit):
    """One line of text that cannot break the details block"""
    return re.sub(r"-{3,}", "-", " ".join(str(value or "").split()))[:limit]

def details_of(record):
    return [record.get(key, "") for key in ("title", "type", "source", "university", "concerns")]

def indexed_documents():
    """{file: (chunks, details)} exactly as the chatbot sees them now"""
    try:
        saved = chromadb.PersistentClient("index").get_collection("knowledge_base").get()
    except Exception:
        return {}   # no index yet
    files = {}
    for name, text, details in zip(saved["ids"], saved["documents"], saved["metadatas"]):
        chunks, _ = files.setdefault(details["file"], ({}, details_of(details)))
        chunks[int(name.rsplit("#", 1)[1])] = text
    return {file: ([chunks[i] for i in sorted(chunks)], details) for file, (chunks, details) in files.items()}

def problem(message, code=400):
    return jsonify(error=message), code

@manager.get("/manage")
def page():
    return send_from_directory("web", "manage.html")

@manager.get("/documents")
def list_all():
    stored = indexed_documents()
    links = ontology_links()
    documents = load_documents()
    for doc in documents:
        chunks = split_into_chunks(doc["text"])
        doc["words"], doc["chunks"] = len(doc["text"].split()), len(chunks)
        doc["fixed"] = links.get(doc["file"], [])   # concerns written in counselling.ttl
        doc["ready"] = stored.pop(doc["file"], None) == (chunks, details_of(doc))
    # Anything still in 'stored' was removed from kb/ but is still in the index
    return jsonify(documents=documents, removed_but_indexed=len(stored),
                   universities=universities(), concerns=concern_names())

@manager.post("/documents")
def save():
    data = request.get_json()
    title, source = clean(data.get("title"), 120), clean(data.get("source"), 500)
    text = str(data.get("text") or "").strip()[:50000]
    kind = data.get("type")
    university = clean(data.get("university"), 40) if kind == "institutional" else SHARED
    chosen = [c for c in data.get("concerns", []) if c in concern_names()]

    if not title or not text:
        return problem("Add a title and the document text.")
    if kind not in ("general", "institutional"):
        return problem("Choose the document type.")
    if not university or (kind == "institutional" and university == SHARED):
        return problem("Add the name of the university.")
    if not re.match(r"https?://\S+$", source):
        return problem("Add the link to the original page. It must start with http:// or https://")

    with lock:
        if data.get("file"):
            path = find_file(str(data["file"]))
            if not path:
                return problem("That document no longer exists. Refresh the page.", 404)
        else:
            base = re.sub(r"[^a-z0-9]+", "_", f"{university} {title}".lower()).strip("_")[:50] or "document"
            path, number = KB / f"{base}.md", 2
            while path.exists():
                path, number = KB / f"{base}_{number}.md", number + 1

        lines = [f"title: {title}", f"type: {kind}", f"source: {source}", f"university: {university}"]
        if chosen:
            lines.append(f"concerns: {', '.join(chosen)}")
        path.write_text("---\n" + "\n".join(lines) + "\n---\n" + text + "\n", encoding="utf-8")
    return jsonify(document=load_document(path))

@manager.post("/documents/remove")
def remove():
    path = find_file(str(request.get_json().get("file", "")))
    if not path:
        return problem("That document no longer exists. Refresh the page.", 404)
    with lock:
        # Moved, not erased, so a mistake can be undone
        folder = KB / "_removed"
        folder.mkdir(exist_ok=True)
        kept = folder / f"{datetime.now():%Y%m%d_%H%M%S}_{path.name}"
        path.rename(kept)
    return jsonify(removed=kept.name)

@manager.post("/documents/restore")
def restore():
    name = str(request.get_json().get("removed", ""))
    kept = KB / "_removed" / name
    if not re.fullmatch(r"\d{8}_\d{6}_\w+\.md", name) or not kept.is_file():
        return problem("That document can't be restored.", 404)
    path = KB / name[16:]   # the part after the date and time
    with lock:
        if path.exists():
            return problem("A document with the same file name already exists.")
        kept.rename(path)
    return jsonify(ok=True)

@manager.post("/index")
def update_index():
    request.get_json()
    if not load_documents():
        return problem("Add at least one document first.")
    with lock:
        try:
            chunks = build_index()
        except Exception as error:
            print("Index error:", error)
            return problem("The index was not updated. Check that Ollama is running, then try again.", 500)
        link_added_documents()
    return jsonify(chunks=chunks)
