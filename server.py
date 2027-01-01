"""Web server for the chatbot. Run: python server.py, then open http://127.0.0.1:8000"""
from flask import Flask, jsonify, request, send_from_directory
from step5_rag import MODEL
from kb_manager import manager, universities
from university import DEFAULT, current
from step8_safe_chat import add_context, respond

app = Flask(__name__, static_folder="web", static_url_path="/web")
app.register_blueprint(manager)

@app.get("/")
def home():
    return send_from_directory("web", "index.html")

@app.get("/model")
def model():
    return jsonify(model=MODEL, universities=universities(), default=DEFAULT)

@app.post("/ask")
def ask():
    data = request.get_json()
    question = str(data.get("question", "")).strip()[:1000]
    if not question:
        return jsonify(error="Please type a question."), 400

    chosen = str(data.get("university", DEFAULT))
    if chosen not in universities():
        return jsonify(error="Choose a university from the list."), 400
    current.set(chosen)

    try:
        # The page sends the earlier question, so follow-up messages keep their meaning
        previous = str(data.get("previous", "")).strip()[:1000]
        question = add_context(question, previous, str(data.get("previous_type", "")))
        r = respond(question, use_ontology=bool(data.get("use_ontology", True)))
    except Exception as error:
        app.logger.error("Chatbot error: %s", error)
        return jsonify(error="The chatbot could not answer. Check that Ollama is running, then ask again."), 500

    # Send only what the page needs
    hits = [{key: hit[key] for key in ("title", "file", "type", "source", "text",
                                       "similarity", "score", "boosted")} for hit in r["hits"]]
    return jsonify(question=question, type=r["type"], reason=r["reason"], reply=r["reply"],
                   concerns=r["concerns"], expanded=r.get("expanded", ""), hits=hits)

if __name__ == "__main__":
    # 127.0.0.1 means only this computer can open the page
    app.run(host="127.0.0.1", port=8000)
