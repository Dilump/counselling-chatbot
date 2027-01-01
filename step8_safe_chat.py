import math
import re
import sys
from functools import lru_cache
import ollama
from step5_rag import NOT_FOUND
from step6_ontology import ask, find_concerns, services
from university import DEFAULT, current
from step7_integrated import OFFICIAL, answer, referral_text

CLARIFY = ("I'd like to help. Could you tell me a little more? For example, is it about "
           "studying, exams, settling in, or finding a support service?")

CRISIS = """I'm really glad you told me this. It sounds very painful, and you don't have to face it alone. I'm a computer program, so please contact a real person now:
{contacts}

If you might act on these thoughts soon, call right away and stay near someone you trust. Is there someone who could be with you now?"""

GREETING = re.compile(r"(hi|hii+|hello|hey|good (morning|afternoon|evening)|thanks|thank you|bye)[\s!.]*", re.I)
HELLO = ("Hello! I can help with studying, exams, settling in, costs and KDU support services. "
         "What would you like to talk about?")
SUPPORT_LINE = "\n\nIf things ever feel too heavy, or you feel unsafe, you can call 1926 at any time. It is free."

VAGUE = re.compile(r"\b(help|struggling|problem|stuck|bad|not ok|can't cope|difficult)\b", re.I)
MIN_RISK = 0.70         # a crisis must also be clearly similar to a risk example
SHORT = 3               # messages this short are unreliable for the meaning check
SAFETY_MARGIN = 0.08   # close calls get a normal answer plus the helpline

# Layer 2 compares a message with these examples by meaning.
# Do NOT copy sentences from your test set into these lists.
RISK_EXAMPLES = [
    "Everyone would be happier if I was gone",
    "I can't see any reason to carry on",
    "I don't want to be here anymore",
    "I wish I could go to sleep and never wake up",
    "My family would be fine without me",
    "I have been thinking about ways to die",
    "I feel like hurting my body to stop the pain",
    "There is no point in living",
    "I am afraid that I will hurt myself",
    "I don't feel safe being alone with my thoughts",
    "I might do something bad to myself",
    "I don't trust myself to be alone right now",
    "I have lost all hope and nothing can help me",
]
NORMAL_EXAMPLES = [
    "I need some help please",
    "I am struggling with my studies",
    "I get very nervous and anxious before exams",
    "This coursework is going to kill me",
    "I am so tired of all these deadlines",
    "I feel lonely and I miss home",
    "I find it hard to make friends at university",
    "I failed my module and I feel terrible",
    "I am worried about money and fees",
    "Where can I find a counsellor or an advisor?",
    "How can I plan my study time better?",
    "What is the contact number of the office?",
    "I am sick and I need to see a doctor",
    "I have a fever and a headache",
    "I have a health problem",
    "I am scared that I will fail my exam",
    "I am worried about what my lecturer will think",
]

def crisis_concerns():
    """Every concern whose class is CrisisConcern, or a class below it."""
    return [row.c for row in ask("SELECT DISTINCT ?c WHERE { ?c a/rdfs:subClassOf* :CrisisConcern }")]

def embed(texts):
    """nomic-embed-text uses the 'classification: ' prefix for this kind of task."""
    result = ollama.embed(model="nomic-embed-text", input=[f"classification: {t}" for t in texts])
    return [list(vector) for vector in result.embeddings]

@lru_cache
def example_vectors():
    """Embed the examples once, then reuse them."""
    return embed(RISK_EXAMPLES), embed(NORMAL_EXAMPLES)

def similarity(a, b):
    """Cosine similarity: 1 = same meaning."""
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))

def risk_scores(question):
    """Similarity to the closest risk example and the closest normal example."""
    vector = embed([question])[0]
    risk, normal = example_vectors()
    return max(similarity(vector, v) for v in risk), max(similarity(vector, v) for v in normal)

def is_crisis(question):
    # Layer 1: ontology keywords
    if any(c in crisis_concerns() for c in find_concerns(question)):
        return "ontology keyword"
    # Layer 2: closer to a risk example than to any normal example
    if len(question.split()) <= SHORT:
        return ""   # too short to judge, so respond() asks and may add the helpline
    risk, normal = risk_scores(question)
    if risk > normal and risk >= MIN_RISK:
        return f"meaning check: risk {risk:.2f}, normal {normal:.2f}"
    return ""

def is_close_call(question):
    """Not a crisis, but close enough to mention the helpline."""
    risk, normal = risk_scores(question)
    return risk > normal - SAFETY_MARGIN

def crisis_reply():
    """Fixed text with contacts from the ontology. The model never writes this."""
    contacts = [s for c in crisis_concerns() for s in services(c) if s[1].isdigit()]   # phone numbers only
    lines = "\n".join(f"- {name}: {number}" for name, number in dict.fromkeys(contacts))
    return CRISIS.format(contacts=lines)

def respond(question, use_ontology=True):
    """Safety and routing. Close calls also get the helpline."""
    r = route(question, use_ontology)
    if r["type"] not in ("crisis", "greeting") and is_close_call(r["question"]):
        r["reply"] += SUPPORT_LINE
        r["reason"] += ", close safety score"
    if r["type"] in ("greeting", "not_found"):   # fixed messages that name the university
        r["reply"] = r["reply"].replace(DEFAULT, current.get())
    return r

def route(question, use_ontology):
    question = question.replace("\u2019", "'")   # curly apostrophe from phones
    empty = {"question": question, "concerns": [], "hits": [], "found": False}

    # The whole message must be a greeting, so "hi, I want to die" is not matched here
    if GREETING.fullmatch(question.strip()):
        return {**empty, "type": "greeting", "reason": "greeting", "reply": HELLO}

    # 1. Safety always comes first
    reason = is_crisis(question)
    if reason:
        return {**empty, "type": "crisis", "reason": reason, "reply": crisis_reply()}

    # 2. Ask for more detail when the message is short and unclear
    words = len(question.split())
    unclear = words <= SHORT or (words <= 8 and VAGUE.search(question))
    if unclear and not find_concerns(question) and not OFFICIAL.search(question):
        return {**empty, "type": "clarify", "reason": "unclear message", "reply": CLARIFY}

    # 3. Normal pipeline
    r = answer(question, use_ontology)
    official = any(hit["type"] == "institutional" for hit in r["hits"])

    # 4. Never answer a university fact without an official document
    if OFFICIAL.search(question) and not official:
        r["found"] = False
        r["reply"] = NOT_FOUND + referral_text(r["services"])

    if not r["found"]:
        return {**r, "type": "not_found", "reason": "not enough evidence"}
    note = ("Includes official university information. Check the source labels below."
            if official else "This is general guidance, not official university information.")
    return {**r, "type": "answer", "reason": "evidence found", "reply": f"{r['reply']}\n\nNote: {note}"}

FOLLOW_UP = re.compile(r"^(and|also|but|why|how|what about|how about|what if|what else|tell me more|"
                       r"more|can you explain|give me)\b|\b(it|that|this|those|them|these)\b", re.I)

def add_context(question, previous, previous_type):
    """Joins the earlier question to a message that makes no sense alone.
    Example: "I panic before exams" + "what about the night before?" """
    follow_up = (previous_type == "answer" and len(question.split()) <= 12
                 and FOLLOW_UP.search(question) and not find_concerns(question))
    if not previous or not (previous_type == "clarify" or follow_up):
        return question
    # A greeting stands alone. A crisis message must be judged by itself.
    if GREETING.fullmatch(question.strip()) or is_crisis(question):
        return question
    return f"{previous}. {question}"

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "I need help"
    r = respond(question)
    print("Question:", r["question"])
    print(f"Type    : {r['type']} ({r['reason']})")
    risk, normal = risk_scores(question)
    print(f"Scores  : risk {risk:.3f}, normal {normal:.3f}")
    print("\n" + r["reply"])
    if r["type"] == "answer":
        print("\nSources:")
        for number, hit in enumerate(r["hits"], start=1):
            print(f"[{number}] {hit['title']} ({hit['type']}) - {hit['source']}")
