import sys
import ollama
from step4_retrieve import retrieve

MODEL = "qwen2.5:1.5b"   # use the name of the model you downloaded
MIN_SIMILARITY = 0.54

NOT_FOUND = ("I can't help with that one, because my documents don't cover it. "
             "I can help with studying, exams, settling in, costs and KDU support services. "
             "For other university questions, please check the official KDU website.")

RULES = """You are a support assistant for university students. You are not a counsellor.
Rules:
- Use ONLY the evidence given. Do not add other facts.
- Put the evidence number after each point, like [1].
- If the evidence does not answer the question, reply only with NOT_FOUND.
- Never invent phone numbers, emails, places, dates or policies.
- Never diagnose the student.
- Speak directly to the student as "you". Never write "the student".
- Start with one short, kind sentence, then give 2 to 4 practical steps.
- Use simple words. Use at most 120 words."""

def build_prompt(question, hits):
    evidence = ""
    for number, hit in enumerate(hits, start=1):
        evidence += f"[{number}] ({hit['type']}) {hit['title']}\n{hit['text']}\n\n"
    return f"Evidence:\n{evidence}Student question: {question}"

def answer(question):
    hits = retrieve(question)

    # Protection 1: the evidence is too weak
    if hits[0]["similarity"] < MIN_SIMILARITY:
        return NOT_FOUND, []

    response = ollama.chat(
        model=MODEL,
        messages=[
            {"role": "system", "content": RULES},
            {"role": "user", "content": build_prompt(question, hits)},
        ],
        options={"temperature": 0.2},   # low = less random
    )
    reply = response.message.content.strip()

    # Protection 2: the model says the evidence has no answer
    if "NOT_FOUND" in reply:
        return NOT_FOUND, []
    return reply, hits

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "My mind goes blank in exams"
    reply, sources = answer(question)
    print("Question:", question)
    print("\n" + reply)
    if sources:
        print("\nSources:")
        for number, hit in enumerate(sources, start=1):
            print(f"[{number}] {hit['title']} ({hit['type']}) - {hit['source']}")