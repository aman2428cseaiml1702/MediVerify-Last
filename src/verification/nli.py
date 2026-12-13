"""Score passage relationships with local multilingual DeBERTa."""

from functools import lru_cache
import logging

from .passages import evidence_passage


log = logging.getLogger(__name__)
NLI_MODEL = "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli"


@lru_cache(maxsize=1)
def _nli():
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(NLI_MODEL, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(
        NLI_MODEL, local_files_only=True
    ).to(device).eval()
    labels = {name.lower(): int(index) for index, name in model.config.id2label.items()}
    if set(labels) != {"entailment", "neutral", "contradiction"}:
        raise ValueError("Unexpected DeBERTa NLI label mapping")
    return model, tokenizer, labels


def score_pairs(pairs):
    """Return DeBERTa probabilities for each premise and hypothesis pair."""
    if not pairs:
        return []
    import torch

    try:
        model, tokenizer, labels = _nli()
        tokens = tokenizer(
            [premise[:5000] for premise, _ in pairs],
            [hypothesis[:350] for _, hypothesis in pairs],
            padding=True, truncation="only_first", max_length=512, return_tensors="pt",
        ).to(model.device)
        with torch.inference_mode():
            probabilities = model(**tokens).logits.softmax(dim=-1).tolist()
    except (OSError, ValueError, ImportError, RuntimeError):
        log.exception("DeBERTa verification unavailable")
        return []
    return [{name: row[column] for name, column in labels.items()} for row in probabilities]


def verify_evidence(proposition, evidence, minimum_similarity):
    """Score evidence premises against the proposition without using source labels."""
    passages = [
        (index, text) for index, item in enumerate(evidence, 1)
        if item.get("similarity_score", 0) >= minimum_similarity
        and (text := evidence_passage(item))
    ]
    scores = score_pairs([(text, proposition) for _, text in passages])
    return {index: score for (index, _), score in zip(passages, scores)}
