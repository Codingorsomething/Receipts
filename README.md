# Receipts: an on-device assistant that must prove every answer

Small models sound sure when they are wrong. Receipts treats the model as a witness, not a judge:
code checks its quote, numbers and wording against the PDF, shows the highlighted page, or refuses.

## Run (under 10 minutes, mostly the 1.5 GB model download)

1. Install Python 3.10+ and Ollama (ollama.com)
2. `ollama pull granite3.3:2b`
3. `pip install -r requirements.txt`
4. Put your 40+ page text PDF here as `doc.pdf`
5. `streamlit run app.py`

Test: `python evaluate.py` writes `results.csv` and `RESULTS.md`.
After setup it works with Wi-Fi off.

## How it works

PDF > page-tagged passages > BM25 top 4 > local model returns answer + quote > proof gate > highlighted page

## Limits

The gate checks that evidence exists, not that the reasoning is right. BM25 misses synonyms. No scanned PDFs.
Auto grading is keyword based: hand-check results.csv. The network block covers this app process, not the Ollama service.

## Three worst failures and next fixes



Hard questions were frequently refused: Only 1/10 hard questions passed the proof gate. The BM25 retriever may not retrieve the most relevant passages.

Next fix: Improve retrieval using better chunking, query expansion and semantic search.



Answerable questions were incorrectly refused: 7 answerable questions were rejected by the proof gate.

Next fix: Improve quote matching and answer validation while maintaining strict evidence requirements.



Some made-up or incorrect answers still passed: 3/25 questions were graded as made-up or wrong after the proof gate.

Next fix: Strengthen answer-to-evidence consistency checks and manually review borderline cases.



Evaluation used Granite 3.3 2B with 300-word chunks. Average response time was 56.2 seconds and peak process memory was 2,987 MB.

