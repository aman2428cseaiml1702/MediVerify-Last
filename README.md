---
title: MedVerify
emoji: "🩺"
colorFrom: gray
colorTo: green
sdk: gradio
sdk_version: 6.30.0
python_version: "3.11"
app_file: src/app.py
preload_from_hub:
  - MoritzLaurer/mDeBERTa-v3-base-mnli-xnli config.json,model.safetensors,tokenizer.json,tokenizer_config.json,special_tokens_map.json,spm.model,added_tokens.json
---

<div align="center">
  <img src="src/web/medverify-heart.png" width="126" alt="Silver anatomical heart">
  <h1>MedVerify</h1>
  <p><strong>Check a health claim. Read the passages behind the verdict.</strong></p>
  <p>English &nbsp; · &nbsp; हिन्दी &nbsp; · &nbsp; Hinglish</p>
  <p>
    <img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-306998?style=flat-square&amp;logo=python&amp;logoColor=white">
    <img alt="Gradio interface" src="https://img.shields.io/badge/Gradio-Interface-e26533?style=flat-square&amp;logo=gradio&amp;logoColor=white">
    <img alt="MiniLM and FAISS retrieval" src="https://img.shields.io/badge/Retrieval-MiniLM%20%2B%20FAISS-16785f?style=flat-square">
    <img alt="mDeBERTa verification" src="https://img.shields.io/badge/Verification-mDeBERTa-6351a2?style=flat-square">
  </p>
  <p><a href="#quick-start">Quick start</a> &nbsp; · &nbsp; <a href="#try-a-claim">Try a claim</a> &nbsp; · &nbsp; <a href="#how-verdicts-work">Verdict rules</a> &nbsp; · &nbsp; <a href="#research-results">Research results</a> &nbsp; · &nbsp; <a href="deploy/README.md">Deploy</a></p>
</div>

---

MedVerify searches a curated collection or live biomedical sources for evidence about a health claim. Open the articles, compare conflicting passages, and see how each passage contributed to the verdict.

## Try a claim

Click **Fill demo credentials** and **Sign in**. Paste one of these questions into **Health claim**, choose a retrieval mode, and click **Verify claim**.

| Language | Same question in three forms |
|:---|:---|
| English | Can regular walking help lower blood pressure? |
| हिन्दी | क्या रोज़ पैदल चलने से ब्लड प्रेशर कम हो सकता है? |
| Hinglish | Kya roz paidal chalne se blood pressure kam ho sakta hai? |

Open **Retrieved evidence** and compare the excerpts. A high cosine match means a passage is close to your topic. Check whether the study measured the outcome you asked about. Use **Search history** to revisit a claim during the session, or **Refresh evidence** to run the search again.

## Two ways to find evidence

| Curated collection | Live biomedical search |
|:---|:---|
| Searches **6,694 bundled records** using multilingual MiniLM embeddings and FAISS. | Queries providers in parallel, removes duplicate papers, and ranks passages across responding sources. |
| Use it to compare phrasing across languages against the same collection. | Use it to explore recent literature and see which providers returned usable passages. |
| Shows ranked excerpts, article details, and links. | Shows provider status, top matches, selected passages, and context-only records. |

<details>
<summary><strong>Live providers and the evidence they return</strong></summary>

| Providers queried in parallel. MiniLM ranks candidate passages across responding providers |
| **Evidence display** | Ranked articles, excerpts, and source links | Provider status, top matches, and selected passages |
| **Empty search** | **Uncertain** when evidence is insufficient | **Uncertain**, with related curated context when available |

```mermaid
flowchart LR
    A["Health claim"] --> B["Interpret claim"]
    B --> C{"Retrieval mode"}
    C --> D["Curated MiniLM and FAISS index"]
    C --> E["Live provider search"]
    D --> G["Select eligible passages"]
    E --> F["Rank and deduplicate"]
    F --> G
    G --> H["mDeBERTa passage scoring"]
    G -. "Optional" .-> I["Gemini evidence review"]
    H --> J["Verdict and source links"]
    I --> J
```

### Live sources

| Provider | What MedVerify uses |
|---|---|
| **NCBI PubMed Central** | Biomedical literature and available abstracts |
| **Europe PMC** | Indexed literature and abstracts. An EMBL-EBI search fallback can surface context during service failures |
| **ClinicalTrials.gov** | Trial registration summaries shown as context |
| **WHO IRIS** | WHO repository records and available summaries |
| **Google Fact Check Tools** | Published claim reviews when configured with its own API key |

Before verdict scoring, Live mode deduplicates papers using DOI, normalized title, or URL. The provider table shows which records were selected, which remained candidates, and which were context only.

</details>

## How verdicts work

The three circles show **average model scores across evaluated passages**. Support measures how strongly the passages back the claim. Contradiction measures how strongly they oppose it. Uncertainty shows the average neutral score.

| Verdict | How to read it |
|:---|:---|
| 🟢 **Supported** | Support leads contradiction and meets the minimum average. The app flags limited support when the strongest supporting passage scores below 60%. |
| 🔴 **Refuted** | Contradiction meets the average threshold and has a strong passage or corroboration from distinct sources. |
| 🟠 **Uncertain** | Evidence is missing or inconclusive, or Gemini and mDeBERTa give opposite decisive verdicts. |
| ⚪ **Non-health** | The domain check classifies the input as outside the medical scope. |

<details>
<summary><strong>Scoring thresholds and optional Gemini review</strong></summary>

- **Supported** requires mean support of at least 15% and higher mean support than contradiction. A passage reaching 60% support qualifies as strong support under the model rule.
- **Refuted** requires mean contradiction of at least 20% and at least as much contradiction as support. It also requires one passage reaching 60% contradiction or two distinct articles each exceeding 50% contradiction.
- **Gemini** can explain the answer with citations. A direct Supported versus Refuted disagreement changes a decisive local result to Uncertain. An inconclusive Gemini review leaves the local verdict in place.

See the [passage scorer](src/verification/nli.py) and [verdict rules](src/verification/verdict_engine.py).

</details>

> [!NOTE]
> MedVerify is a research prototype. The percentages describe how the model interprets the retrieved passages. They do not estimate the probability that a medical claim is true. Consult a qualified clinician for personal medical decisions.

## Architecture

```mermaid
flowchart TD
    A["Health claim · English / Hindi / Hinglish"] --> B["Interpret the claim and prepare a query"]
    B --> C{"Selected retrieval mode"}
    C -->|Curated| D["MiniLM + FAISS"]
    C -->|Live| E["Search providers, deduplicate and rank"]
    D --> F["Select relevant passages"]
    E --> F
    F --> G["mDeBERTa scores each passage"]
    F -.-> H["Optional Gemini review"]
    G --> I["Apply verdict rules and check for disagreement"]
    H --> I
    I --> J["Verdict, passage scores and source links"]
    classDef green fill:#103c34,stroke:#6ed9b3,color:#e3fff5
    classDef dark fill:#19212b,stroke:#7d94aa,color:#eef6ff
    classDef violet fill:#332750,stroke:#b7a0ed,color:#f1ecff
    class A,J green
    class B,C,D,E,F,G,I dark
    class H violet
```

## Quick start

Use **Python 3.11**. Curated verification works without an API key.

**1. Clone the repository and create a virtual environment.**

```bash
git clone https://github.com/aman2428cseaiml1702/MediVerify-Last.git
cd MediVerify-Last
python -m venv .venv
```

**2. Activate the environment.** In Windows PowerShell, run `.venv\Scripts\Activate.ps1`. On macOS or Linux, run `source .venv/bin/activate`.

**3. Install dependencies and cache the verifier before the first claim.** The app loads mDeBERTa from the local Hugging Face cache. MiniLM may download on first use.

```bash
python -m pip install -r requirements.txt sentencepiece "huggingface_hub>=0.34"
hf download MoritzLaurer/mDeBERTa-v3-base-mnli-xnli config.json model.safetensors tokenizer.json tokenizer_config.json special_tokens_map.json spm.model added_tokens.json
python -m src.app
```

Open **[MedVerify at 127.0.0.1:7860](http://127.0.0.1:7860/)** and use the public demo sign-in.

<details>
<summary><strong>Optional Gemini and Google Fact Check keys</strong></summary>

Create a local `.env` at the repository root. Each service uses its own key.

```dotenv
GEMINI_API_KEY=
GOOGLE_FACTCHECK_API_KEY=
```

With Gemini enabled, the app can send claims and relevant passages to Gemini for interpretation, evidence review, and follow-up answers. Live search sends search terms to external providers. Keep credentials in local or hosting environment settings. Anyone using the public demo can consume configured API quotas.

</details>

<details>
<summary><strong>Curated data and embeddings</strong></summary>

The [evidence CSV](data/evidence_dataset.csv) and [MiniLM embeddings](data/evidence_embeddings.npy) form a matching pair. The public export excludes 2,000 MEDIQ records and the original source workbook containing them. The [preparation script](scripts/prepare_mode1_dataset.py) can use a locally supplied workbook.

</details>

## Explore the project

| Area | Where to look |
|:---|:---|
| **Website** | [Gradio entry point](src/app.py) · [Sign-in and history](src/web/auth.py) · [Interface](src/web/ui.py) · [Styles](src/web/medverify.css) |
| **Claim processing** | [Language and claim interpretation](src/intake/) · [Verification workflow](src/workflow/verification.py) |
| **Evidence** | [Curated and live ranking](src/retrieval/rag_engine.py) · [Provider connectors](src/retrieval/live_retriever.py) |
| **Models** | [DeBERTa scoring](src/verification/nli.py) · [Gemini review](src/verification/ai_review.py) · [Verdict engine](src/verification/verdict_engine.py) |
| **Research** | [Project notebook](notebooks/Multilingual_Healthcare_Misinformation_RAG.ipynb) · [Dataset analysis](scripts/eda.py) |
| **Tests** | [Verification pipeline](tests/test_pipeline.py) · [Demo sign-in and history](tests/test_auth.py) · [Live provider check](tests/live_e2e.py) |

Run the local unit tests with `python -m unittest discover -s tests -p "test_*.py"`.

## Deployment

Follow the [deployment guide](deploy/README.md) for Hugging Face Spaces, Vercel forwarding, and Render. For Render, use the [CPU build script](deploy/render/build.sh) and start the service with `python -m src.app`.

---

## Inside a verification

**“Does intervention X reduce symptom Y in adults?”** Imagine three papers mention X. The first describes a planned trial, the second reports findings, and the third studies a different symptom. Only one directly answers the question.

| Passage | Cosine match | Support | Contradiction | Neutral |
|:---|---:|---:|---:|---:|
| Trial protocol, results pending | **0.89** | 5% | 5% | 90% |
| Adult trial reporting a reduction in Y | 0.81 | **80%** | 5% | 15% |
| Study reporting a different symptom | 0.68 | 5% | 20% | 75% |
| **Mean across scored passages** | | **30%** | **10%** | **60%** |

*Illustrative scores for a fictional claim.* The protocol has the closest wording. The second passage provides the strongest support. The local verdict is **Supported** because mean support clears 15%, leads contradiction, and one passage reaches 60% support. The neutral circle is still the largest because two passages give little information about the outcome.

<details>
<summary><strong>How the app calculates the three circles</strong></summary>

For each passage, mDeBERTa reads the evidence as the premise and the interpreted claim as the hypothesis. Softmax converts its three raw scores into probabilities for support, contradiction, and neutrality.

$$
p_{i,k} = \frac{\exp(z_{i,k})}{\sum_{j \in \{S,C,N\}} \exp(z_{i,j})}
$$

Here, $i$ identifies the passage and $k$ identifies the label. The website averages each label over the $m$ passages that received scores.

$$
\mathrm{DisplayedScore}_k = \frac{100}{m}\sum_{i=1}^{m}p_{i,k}
$$

The support circle in the example is **(5 + 80 + 5) ÷ 3 = 30%**. Cosine similarity helps select the passages. Each evaluated passage contributes equally to the mean.

</details>

### When Gemini and mDeBERTa disagree

| Local verdict | Gemini review | Final verdict |
|:---|:---|:---|
| Supported | Supported | 🟢 Supported |
| Supported | Refuted | 🟠 Uncertain |
| Refuted | Supported | 🟠 Uncertain |
| Refuted | Uncertain or unavailable | 🔴 Refuted |
| Uncertain | Supported or Refuted | 🟠 Uncertain |

The review can change the verdict while the circles continue to show the local passage scores. See the [evidence review prompt](src/verification/ai_review.py) and [decision logic](src/verification/verdict_engine.py).

## Research results

### Does adding live evidence improve verification?

The research pilot ran **the same 90 claims** through three retrieval modes, with 30 claims each in English, Hindi, and Hinglish. The combined experiment pooled curated and live results before ranking. The current website offers curated and live modes separately.

| Evidence mode | Correct verdicts | Accuracy | Coverage | Mean top cosine match |
|:---|---:|---:|---:|---:|
| **Curated** | **33 / 90** | **36.67%** | 100% | 0.5658 |
| Live | 10 / 90 | 11.11% | 62.22% | 0.3278 |
| Combined | 31 / 90 | 34.44% | 100% | **0.5981** |

**Combined search ranked closer matches first on average. Curated search got two more verdicts right.** Coverage counts claims for which the pipeline returned a verdict, including Uncertain. Live search reached that point for 56 of 90 claims.

<details>
<summary><strong>Model comparison on the 149- and 210-claim benchmarks</strong></summary>

| Configuration | Accuracy · 149 | Macro-F1 · 149 | Accuracy · 210 | Macro-F1 · 210 |
|:---|---:|---:|---:|---:|
| BM25 | 18.79% | 0.1940 | 35.71% | 0.3305 |
| MiniLM | 26.17% | 0.2927 | **44.29%** | **0.5042** |
| E5 + NLI | 31.54% | 0.2894 | 33.33% | 0.2497 |
| Optimized MiniLM gate + E5 + mDeBERTa | **41.61%** | **0.4107** | 38.57% | 0.4742 |

Accuracy counts how many verdicts matched the reference labels. Macro-F1 gives each verdict class equal weight. The most frequent label alone accounted for 43.62% of the exploratory set and 40.48% of the corpus-derived set.

**Why did the leader change?** On the 210-claim benchmark, the optimized pipeline got 11 more English claims right. MiniLM got 23 more Hindi claims right. Both got 22 of 80 Hinglish claims right. All 30 Hindi reference labels were Uncertain, leaving Hindi support and refutation performance unmeasured.

</details>

> [!IMPORTANT]
> These exploratory results come from earlier research configurations evaluated without Gemini. The team had inspected the 149 claims during development, and the 210 claims came from the corpus plus non-health controls. The current website uses different aggregation rules and still needs an independent evaluation.

## Troubleshooting

<details>
<summary><strong>The page opens, but the first verification is slow</strong></summary>

The first request can load MiniLM, build the in-memory index, and load mDeBERTa. Try a second curated claim and compare the time. If the process restarts during verification, check the host's memory logs. The bundled embeddings save encoding work, while the inference models still occupy RAM.

</details>

<details>
<summary><strong>The score circles are unavailable</strong></summary>

Check whether any passage cleared the 0.22 similarity filter and contained usable text. If eligible passages are present, look for a DeBERTa loading error in the terminal. Run the model download in [Quick start](#quick-start) under the same account and Hugging Face cache location as the app.

</details>

<details>
<summary><strong>A live provider returned records but zero passages were selected</strong></summary>

Check **Retrieved evidence** for duplicate articles and context-only records. A trial registration can describe a planned outcome without reporting results. **Refresh evidence** repeats the search. Switch to curated mode to compare the same claim with the bundled collection.

</details>

<details>
<summary><strong>How can I compare two wordings fairly?</strong></summary>

Start in curated mode, keep Gemini settings fixed, and change one detail at a time. Try adding a negation or changing the population. Compare the interpreted claim, source titles, and passages before comparing the final labels.

</details>

---

<p align="center"><strong>MedVerify</strong> &nbsp; · &nbsp; English &nbsp; / &nbsp; हिन्दी &nbsp; / &nbsp; Hinglish</p>
<p align="center"><a href="#medverify">Back to top ↑</a> &nbsp; · &nbsp; <a href="#quick-start">Run locally</a> &nbsp; · &nbsp; <a href="deploy/README.md">Deployment guide</a></p>
