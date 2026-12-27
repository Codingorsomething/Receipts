import streamlit as st
import core

st.set_page_config(page_title="Receipts", layout="wide")
st.title("Receipts")
st.write("Answers only what your document can prove. Nothing leaves this laptop.")

@st.cache_resource
def load(): return core.Index("doc.pdf")
index = load()
st.sidebar.write(f"Model: {core.MODEL}")
st.sidebar.write(f"Document: {index.pages} pages")
st.sidebar.write("Outbound network: blocked for this app")

q = st.text_input("Ask about the document")
if q:
    with st.spinner("Reading and checking"):
        r = core.ask(index, q)
    left, right = st.columns([2, 3])
    with left:
        if r["ok"]:
            st.success(r["final"])
            st.write(f"> {r['quote']}")
        else:
            st.warning("I can’t prove an answer from this document, so I won’t guess.")
        st.caption(f"{r['reason']}. {r['seconds']} s, {core.memory_mb()} MB")
        with st.expander("Passages the model read"):
            for p, c in r["hits"]: st.write(f"Page {p}: {c}")
    if r["ok"]:
        right.image(core.receipt(index, r["page_used"], r["quote"]))
