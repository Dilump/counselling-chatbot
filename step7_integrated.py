import re
import sys
import ollama
from step4_retrieve import retrieve
from step5_rag import MODEL, MIN_SIMILARITY, NOT_FOUND, RULES, build_prompt
from step6_ontology import find_concerns, related_concerns, recommended_files, services

TOP_K = 3
BOOST = 0.10   # extra score for documents the ontology recommends

# Facts that only an official university page can answer
OFFICIAL = re.compile(r"\b(phone number|telephone|email|contact details|opening hours|office|"
                      r"where is|when is|who is|fee|fees|policy|book an appointment)\b", re.I)

# Used when the ontology confirms that the documents cover the topic
RULES_COVERED = "\n".join(line for line in RULES.splitlines() if "NOT_FOUND" not in line) + """
- The evidence is about this topic, so always give the advice it contains.
- If one part of the question is not covered, say so in one sentence."""

def use_ontology_for(question):
    """Collect everything the ontology knows about this question."""
    concerns = find_concerns(question)
    terms, files, people = [], [], []
    for concern, label in concerns.items():
        terms += [label] + related_concerns(concern)
        files.append(recommended_files(concern))   # one list per concern
        people += [s for s in services(concern) if s not in people]
    terms = list(dict.fromkeys(terms))   # remove repeats, keep the order
    return {"concerns": list(concerns.values()), "terms": terms,
            "files": files, "services": people}

def smart_retrieve(question, info):
    """1. Expand the question. 2. Boost recommended documents. 3. Cover every concern."""
    expanded = question
    if info["terms"]:
        expanded += " (" + ", ".join(info["terms"]) + ")"
    hits = retrieve(expanded, top_k=100)   # score every chunk, the index is small
    for hit in hits:
        hit["boosted"] = any(hit["file"] in files for files in info["files"])
        hit["score"] = hit["similarity"] + (BOOST if hit["boosted"] else 0)
    hits.sort(key=lambda hit: hit["score"], reverse=True)

    # First take the best chunk for each concern, then fill the free places
    chosen = []
    for files in info["files"]:
        best = next((h for h in hits if h["file"] in files and h not in chosen), None)
        if best:
            chosen.append(best)
    for hit in hits:
        if len(chosen) >= TOP_K:
            break
        if hit not in chosen:
            chosen.append(hit)
    return expanded, chosen

def referral_text(people):
    """Written from the ontology, so the model cannot invent a contact."""
    if not people:
        return ""
    text = "\n\nPeople who can help:"
    for name, contact in people:
        text += f"\n- {name}: {contact or 'please check the official university website'}"
    return text

def answer(question, use_ontology=True):
    info = {"concerns": [], "terms": [], "files": [], "services": []}
    if use_ontology:
        info = use_ontology_for(question)
    expanded, hits = smart_retrieve(question, info)
    result = {"question": question, "expanded": expanded, "hits": hits, **info}

    # The cut-off uses the original question, because 0.54 was chosen that way
    best = retrieve(question, top_k=1)[0]["similarity"]
    reply = "NOT_FOUND"
    if best >= MIN_SIMILARITY:
        # The model may refuse only if the ontology recommends none of this evidence,
        # or if the student asks for an official fact such as opening hours
        covered = any(hit["boosted"] for hit in hits) and not OFFICIAL.search(question)
        prompt = build_prompt(question, hits)
        if info["concerns"]:
            prompt += ("\n\nThe student is sharing a problem. Give practical advice from the "
                       f"evidence for each of these concerns: {', '.join(info['concerns'])}.")
        response = ollama.chat(
            model=MODEL,
            messages=[{"role": "system", "content": RULES_COVERED if covered else RULES},
                      {"role": "user", "content": prompt}],
            options={"temperature": 0, "seed": 42},   # same question, same answer
        )
        reply = response.message.content.strip()
        if covered:
            reply = reply.replace("NOT_FOUND", "").strip(" .\n") or "NOT_FOUND"

    result["found"] = "NOT_FOUND" not in reply
    result["reply"] = (reply if result["found"] else NOT_FOUND) + referral_text(info["services"])
    return result

if __name__ == "__main__":
    words = sys.argv[1:]
    plain = "--plain" in words   # --plain = ordinary RAG, without the ontology
    question = " ".join(w for w in words if w != "--plain") or "I panic in exams and keep missing deadlines"

    r = answer(question, use_ontology=not plain)
    print("MODE:", "ordinary RAG" if plain else "RAG + ontology")
    print("1. Question:", r["question"])
    print("2. Concerns:", r["concerns"])
    print("3. Search  :", r["expanded"])
    print("4. Evidence:")
    for hit in r["hits"]:
        print(f"   {hit['score']:.3f}  {hit['file']}{'  (boosted)' if hit['boosted'] else ''}")
    print("5. Answer  :\n" + r["reply"])
    if r["found"]:
        print("\nSources:")
        for number, hit in enumerate(r["hits"], start=1):
            print(f"[{number}] {hit['title']} - {hit['source']}")
