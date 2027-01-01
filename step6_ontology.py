import re
import sys
from rdflib import Graph, Literal, Namespace, RDF, RDFS
from step2_load import load_documents
from university import current

graph = Graph().parse("counselling.ttl")
NS = Namespace("http://example.org/counselling#")

def link_added_documents():
    """Adds documents saved on the manage page to the ontology, using their 'concerns' line."""
    for old in list(graph.subjects(NS.addedOnManagePage, None)):
        graph.remove((old, None, None))
        graph.remove((None, None, old))
    concerns = {str(graph.value(c, RDFS.label)): c for c in set(graph.subjects(NS.keyword, None))}
    for doc in load_documents():
        if not doc.get("concerns"):
            continue
        node = NS["Added_" + doc["file"].removesuffix(".md")]
        graph.add((node, RDF.type, NS.GuidanceDocument))
        graph.add((node, RDFS.label, Literal(doc["title"])))
        graph.add((node, NS.fileName, Literal(doc["file"])))
        graph.add((node, NS.source, Literal(doc["source"])))
        graph.add((node, NS.addedOnManagePage, Literal(True)))
        for label in doc["concerns"].split(","):
            if label.strip() in concerns:
                graph.add((concerns[label.strip()], NS.recommendsResource, node))

PREFIX = """PREFIX : <http://example.org/counselling#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""

def ask(query, concern=None):
    bindings = {"concern": concern} if concern else {}
    return list(graph.query(PREFIX + query, initBindings=bindings))

def find_concerns(question):
    """Match the question to concerns using their keywords."""
    question = question.lower().replace("-", " ")
    concerns = {}
    for row in ask("SELECT ?c ?label ?word WHERE { ?c :keyword ?word ; rdfs:label ?label }"):
        if re.search(r"\b" + re.escape(str(row.word)), question):
            concerns[row.c] = str(row.label)
    return concerns

def related_concerns(concern):
    """^ follows the relationship backwards, because relatedTo works both ways."""
    rows = ask("SELECT DISTINCT ?label WHERE { ?concern (:relatedTo|^:relatedTo)/rdfs:label ?label }", concern)
    return sorted(str(row.label) for row in rows)

def recommended_files(concern):
    rows = ask("SELECT ?file WHERE { ?concern :recommendsResource/:fileName ?file }", concern)
    return sorted(str(row.file) for row in rows)

def services(concern):
    """Direct services, plus referrals inherited from the concern's classes."""
    rows = ask("""SELECT DISTINCT ?name ?contact ?uni ?general WHERE {
        { ?concern :supportedBy ?s }
        UNION
        { ?concern a/rdfs:subClassOf* ?class . ?class :requiresReferral ?s }
        ?s rdfs:label ?name .
        OPTIONAL { ?s :contact ?contact }
        OPTIONAL { ?s :university ?uni ; :generalName ?general }
    }""", concern)
    found = set()
    for row in rows:
        if row.uni and str(row.uni) != current.get():
            found.add((str(row.general), ""))   # another university: never show KDU contacts
        else:
            found.add((str(row.name), str(row.contact or "")))
    return sorted(found)

def ontology_links():
    """{file: concerns} written in counselling.ttl itself, not added on the manage page"""
    links = {}
    for concern, node in graph.subject_objects(NS.recommendsResource):
        if (node, NS.addedOnManagePage, None) not in graph:
            links.setdefault(str(graph.value(node, NS.fileName)), []).append(str(graph.value(concern, RDFS.label)))
    return links

def concern_names():
    return sorted({str(row.label) for row in ask("SELECT ?label WHERE { ?c :keyword ?k ; rdfs:label ?label }")})

link_added_documents()

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "I panic in exams and keep missing deadlines"
    print(f"Ontology: {len(graph)} facts\nQuestion: {question}")
    for concern, label in find_concerns(question).items():
        print(f"\nConcern:   {label}")
        print("Related:  ", related_concerns(concern))
        print("Documents:", recommended_files(concern))
        print("Services: ", services(concern))
