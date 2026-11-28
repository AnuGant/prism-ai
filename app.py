import streamlit as st

from graph import run_research


st.set_page_config(page_title="PRISM AI")
st.title("PRISM AI")
st.caption("Foundation demo. Every question returns the same synthetic evidence.")

with st.form("research"):
    question = st.text_area("Research question")
    submitted = st.form_submit_button("Run research")

if submitted:
    if question.strip():
        st.markdown(run_research(question)["report"])
    else:
        st.warning("Enter a research question.")
