# Ontology enhanced student support chatbot

A local prototype for undergraduate student support. It provides preliminary, evidence linked information about study planning, exams, time management, settling into university, costs, physical health, careers, and KDU support services. It is not a counselling or emergency service and does not diagnose.

## Architecture

```text
Student question
  -> safety and ambiguity routing (step8_safe_chat.py)
  -> ontology keyword matching, related concerns, document recommendations,
     and referrals (counselling.ttl, step6_ontology.py)
  -> question expansion and ontology document boost
  -> semantic retrieval from Chroma using nomic-embed-text
  -> evidence only prompt to qwen2.5:1.5b through Ollama
  -> answer with source links, or explicit insufficient-evidence response
```

The knowledge base is `kb/*.md`. Each file has `title`, `type` (`general` or `institutional`) and `source` metadata. `step2_load.py` checks these fields. `step3_index.py` splits documents into 80 word chunks with 20 word overlap, embeds each chunk, and stores vectors plus source metadata in a persistent Chroma collection under `index/`. The index is generated locally and ignored by Git; rebuild it from the knowledge files when setting up or changing the knowledge base.

The ontology in `counselling.ttl` defines student concern, academic concern, wellbeing concern, crisis concern, support resource, guidance document, and referral service classes. It maps concerns to relevant files and services. `step7_integrated.py` expands queries with ontology labels and related concerns, then gives recommended documents a 0.10 ranking boost. Crisis routing in `step8_safe_chat.py` runs before generation and uses a fixed response with phone contacts from the ontology.

## Requirements

- Python 3.11 or newer (the project was developed with Python 3.13).
- Ollama installed and running locally.
- Ollama models `qwen2.5:1.5b` and `nomic-embed-text`.

Install the Python packages and models:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
ollama pull qwen2.5:1.5b
ollama pull nomic-embed-text
```

Make sure the Ollama service is running. On macOS and Windows, open the Ollama app. On Linux, run `ollama serve` in a separate terminal. Confirm the models are available with `ollama list`.

## Run the chatbot

Build the vector index after starting Ollama:

```bash
python step3_index.py
```

Run the Streamlit interface:

```bash
streamlit run app.py
```

The Flask interface is also available:

```bash
python server.py
```

It listens on `127.0.0.1:8000` and is intended for local use. The Streamlit app is at the URL printed by Streamlit. Neither interface persists chat messages. Ollama inference and embeddings run on the local machine.

## Inspect the pipeline

```bash
python step2_load.py
python step4_retrieve.py "I panic before exams"
python step6_ontology.py "I panic before exams and miss deadlines"
python step7_integrated.py "I panic before exams and miss deadlines"
python step7_integrated.py --plain "I panic before exams and miss deadlines"
```

The `--plain` mode disables ontology-aware expansion and ranking, allowing comparison with ordinary RAG. The web interface exposes the ontology concerns, expanded search text, retrieved passages, similarity scores, and ontology boosts under “How this answer was made.”

## Evaluation

`tests.json` contains 16 fictional representative cases for answers, ambiguity, unsupported questions, crisis routing, and institutional support. The evaluator runs each case in ordinary RAG and ontology mode and writes raw results to `results.csv`:

```bash
python step10_evaluate.py
```

It reports route accuracy, retrieval precision and coverage where expected source files are supplied, concern matching, and citations. Precision is the fraction of retrieved chunks from expected files; coverage is the fraction of expected files retrieved. The test set is small and hand authored, and similarity thresholds and expected files are not independent ground truth. Read the response and retrieved passages before making quality claims. `check_safety.py` is a separate fictional semantic-routing check and requires the embedding model.

## Sources and safety

Institutional facts are labeled separately in the interface. The chatbot abstains if the knowledge base cannot support the answer and applies a stricter source rule to institutional details. The crisis response is model independent. The 1926 National Mental Health Helpline is listed by the [National Institute of Mental Health, Sri Lanka](https://nimh.health.gov.lk/en/1926-national-mental-health-helpline/). The 1990 emergency ambulance service is described by the [1990 Suwa Seriya Foundation](https://www.1990.lk/). For KDU counsellor details, the knowledge base points students to the [KDU counsellors page](https://foc.kdu.ac.lk/counsellors-details/) and the university's [helpline page](https://kdu.ac.lk/kdu-helpline/), since contact numbers may change.

## Assignment report and evidence

The source files, ontology, knowledge documents, and tests in this project can support the assignment's linked evidence. Capture genuine screenshots from your own running environment for the required items: working interface, Ollama model, knowledge base and chunks, retrieved passages, ontology implementation, ontology driven behaviour, end to end flow, and evaluation including abstention and safety. Add figure numbers, captions, and short explanations to the report. Do not use the example test cases as screenshots unless you actually run them in the app. Do not claim evaluation outcomes until you run the evaluator and inspect its outputs.

The assignment also requires a PDF report of at most 25 pages with student and course details, references, actual evaluation analysis, and accessible hyperlinks. These depend on your identity/course details and genuine screenshots/results, so they are not generated by this README. Link the report to this repository or the accessible source files and provide installation instructions as above.
