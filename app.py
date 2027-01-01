import streamlit as st
from step5_rag import MODEL
from step8_safe_chat import respond

st.set_page_config(page_title="Student Support Chatbot", page_icon="🎓")
st.title("Student Support Chatbot")
st.caption("I give general information. I am not a counsellor and I cannot diagnose. "
           "Your chat stays on this computer and is not saved.")

with st.sidebar:
    st.error("**Need urgent help?**\n\nCall **1926** (free, 24 hours)\n\nAmbulance: **1990**")
    use_ontology = st.toggle("Use ontology", value=True)
    show_steps = st.toggle("Show how each answer was made", value=True)
    st.write("Local model:", MODEL)
    if st.button("Clear chat"):
        st.session_state.chat = []

if "chat" not in st.session_state:
    st.session_state.chat = []

def show_result(r):
    """Shows the reply, its sources and the steps behind it."""
    st.markdown(r["reply"])
    if r["type"] == "answer":
        st.markdown("**Sources**")
        for number, hit in enumerate(r["hits"], start=1):
            st.markdown(f"[{number}] [{hit['title']}]({hit['source']}) ({hit['type']})")
    if show_steps:
        with st.expander("How this answer was made"):
            st.write("**Type:**", r["type"], "-", r["reason"])
            st.write("**Ontology concerns:**", ", ".join(r["concerns"]) or "none")
            st.write("**Search text:**", r.get("expanded", "not used"))
            for hit in r["hits"]:
                boost = ", boosted by ontology" if hit["boosted"] else ""
                st.write(f"**{hit['score']:.3f}** {hit['file']}{boost}")
                st.caption(hit["text"])

# Streamlit runs this file again after every message, so redraw the old ones first
for item in st.session_state.chat:
    st.chat_message("user").write(item["user"])
    with st.chat_message("assistant"):
        show_result(item["result"])

message = st.chat_input("What would you like help with?")
if message:
    st.chat_message("user").write(message)

    # If the bot just asked for details, join the new message to the old one
    question = message
    chat = st.session_state.chat
    if chat and chat[-1]["result"]["type"] == "clarify":
        question = f"{chat[-1]['user']}. {message}"

    with st.chat_message("assistant"):
        try:
            with st.spinner("Checking the knowledge base..."):
                result = respond(question, use_ontology)
        except Exception as error:
            st.error(f"Something went wrong. Is Ollama running? ({error})")
            st.stop()
        show_result(result)
    chat.append({"user": message, "result": result})