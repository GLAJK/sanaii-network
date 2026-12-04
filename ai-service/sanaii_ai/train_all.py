"""Train + evaluate every model, save artefacts to models/, and write reports/ (metrics.json, results.md, PNGs).

    python -m sanaii_ai.train_all            # full run (~2-3 min, OCR test included)
    python -m sanaii_ai.train_all --fast     # skip the slow OCR benchmark
"""
import argparse
import json
import random
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (accuracy_score, classification_report, confusion_matrix, f1_score)
from sklearn.model_selection import train_test_split

from .config import DATA_DIR, MODEL_DIR, REPORT_DIR, SEED, SUB_TO_CAT, ALL_SUBS
from .data_ids import make_synthetic_id, render_id_card
from .data_jobs import generate_jobs
from .data_matching import generate_company_ranking, generate_craftsmen, generate_job_ranking
from .id_verify import TrustScorer, generate_trust_data, ocr_available, ocr_national_id, parse_national_id
from .job_classifier import JobClassifier, keyword_baseline
from .matching import new_company_ranker, new_job_ranker, JOB_MODEL_PATH, COMPANY_MODEL_PATH
from .price import PriceEstimator, generate_price_data
from .reviews import ReviewAnalyzer, generate_reviews, LABELS


def _cm_plot(y, p, labels, title, path):
    cm = confusion_matrix(y, p, labels=labels)
    cm = cm / cm.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(0.55 * len(labels) + 3, 0.5 * len(labels) + 2.5))
    im = ax.imshow(cm, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(len(labels)), labels, rotation=60, ha="right")
    ax.set_yticks(range(len(labels)), labels)
    ax.set_xlabel("Predicted"); ax.set_ylabel("True"); ax.set_title(title)
    fig.colorbar(im, fraction=0.046); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)


def _bar(d, title, path, xlabel=""):
    fig, ax = plt.subplots(figsize=(7, 0.35 * len(d) + 1.5))
    ax.barh(list(d)[::-1], list(d.values())[::-1], color="#3b6ea5")
    ax.set_title(title); ax.set_xlabel(xlabel); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)


def main(fast=False):
    t0 = time.time()
    M = {}                                                          # all metrics
    print("[1/7] Job classifier ...")
    jobs = generate_jobs()
    jobs.to_csv(DATA_DIR / "synthetic_jobs.csv", index=False)
    tr, te = train_test_split(jobs, test_size=.2, random_state=SEED, stratify=jobs["subcategory"])
    hybrid = JobClassifier().fit(tr.text, tr.subcategory)
    p_h = hybrid.predict(te.text)
    # honest test: train on phrasings 0-4, test on phrasings 5-6 never seen in training
    tr_u, te_u = jobs[jobs.phrase_id < 5], jobs[jobs.phrase_id >= 5]
    unseen_h = JobClassifier().fit(tr_u.text, tr_u.subcategory)
    unseen_m = JobClassifier(use_lexicon=False).fit(tr_u.text, tr_u.subcategory)
    ph, pm = unseen_h.predict(te_u.text), unseen_m.predict(te_u.text)
    pb = [keyword_baseline(t) for t in te_u.text]
    cat = lambda xs: [SUB_TO_CAT[x] for x in xs]
    M["job_classifier"] = {
        "n_samples": len(jobs), "n_subcategories": len(ALL_SUBS),
        "random_split": {"subcategory_accuracy": round(accuracy_score(te.subcategory, p_h), 4),
                         "subcategory_macro_F1": round(f1_score(te.subcategory, p_h, average="macro"), 4),
                         "category_accuracy": round(accuracy_score(te.category, cat(p_h)), 4)},
        "unseen_phrasing_split": {
            "keyword_baseline": {"subcategory_acc": round(accuracy_score(te_u.subcategory, pb), 4), "category_acc": round(accuracy_score(te_u.category, cat(pb)), 4)},
            "ml_text_only": {"subcategory_acc": round(accuracy_score(te_u.subcategory, pm), 4), "category_acc": round(accuracy_score(te_u.category, cat(pm)), 4)},
            "hybrid_ml_plus_lexicon": {"subcategory_acc": round(accuracy_score(te_u.subcategory, ph), 4), "category_acc": round(accuracy_score(te_u.category, cat(ph)), 4),
                                       "subcategory_macro_F1": round(f1_score(te_u.subcategory, ph, average="macro"), 4)}},
    }
    _cm_plot(te_u.subcategory, ph, ALL_SUBS, "Job classifier - unseen phrasings (row-normalised)", REPORT_DIR / "cm_job_classifier.png")
    JobClassifier().fit(jobs.text, jobs.subcategory).save()

    print("[2/7] Smart matching (customer jobs) ...")
    craftsmen = generate_craftsmen()
    craftsmen.to_csv(DATA_DIR / "synthetic_craftsmen.csv", index=False)
    jr = generate_job_ranking(craftsmen)
    rng = np.random.default_rng(SEED)
    test_ids = set(rng.choice(jr.job_id.unique(), int(.2 * jr.job_id.nunique()), replace=False))
    r = new_job_ranker().fit(jr[~jr.job_id.isin(test_ids)])
    M["job_matching"] = {"n_ranking_rows": len(jr), "test_jobs": len(test_ids),
                         "results_same_trade_candidates": r.evaluate(jr[jr.job_id.isin(test_ids)]),
                         "feature_importance": {k: float(v) for k, v in r.feature_importance(jr[jr.job_id.isin(test_ids)]).items()}}
    _bar({k: v for k, v in M["job_matching"]["feature_importance"].items() if k != "category_match"},
         "Job matching - permutation importance (same-trade features)", REPORT_DIR / "importance_job_matching.png", "drop in R2 when shuffled")
    new_job_ranker().fit(jr).save(JOB_MODEL_PATH)

    print("[3/7] Company-to-craftsman matching ...")
    cr = generate_company_ranking(craftsmen)
    test_ids = set(rng.choice(cr.request_id.unique(), int(.2 * cr.request_id.nunique()), replace=False))
    rc = new_company_ranker().fit(cr[~cr.request_id.isin(test_ids)])
    M["company_matching"] = {"n_ranking_rows": len(cr), "test_requests": len(test_ids),
                             "results_same_trade_candidates": rc.evaluate(cr[cr.request_id.isin(test_ids)])}
    new_company_ranker().fit(cr).save(COMPANY_MODEL_PATH)

    print("[4/7] Price estimation ...")
    pdata = generate_price_data()
    pdata.to_csv(DATA_DIR / "synthetic_prices.csv", index=False)
    ptr, pte = train_test_split(pdata, test_size=.2, random_state=SEED)
    pe = PriceEstimator().fit(ptr)
    M["price_estimation"] = {"n_samples": len(pdata), **pe.evaluate(pte)}
    pr = pe.predict(pte)
    fig, ax = plt.subplots(figsize=(5, 5))
    ax.scatter(pte["price"], pr["median"], s=4, alpha=.35); mx = pte["price"].max()
    ax.plot([0, mx], [0, mx], "r--", lw=1); ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Actual price (EGP)"); ax.set_ylabel("Predicted median (EGP)"); ax.set_title("Price estimation (test set)")
    fig.tight_layout(); fig.savefig(REPORT_DIR / "price_pred_vs_actual.png", dpi=130); plt.close(fig)
    PriceEstimator().fit(pdata).save()

    print("[5/7] Review analysis ...")
    rv = generate_reviews()
    rv.to_csv(DATA_DIR / "synthetic_reviews.csv", index=False)
    rtr, rte = train_test_split(rv, test_size=.25, random_state=SEED, stratify=rv["label"])
    ra = ReviewAnalyzer().fit(rtr)
    pr_, pb_ = ra.predict(rte), ra.baseline_predict(rte)
    rep = lambda p: {k: {m: round(v, 3) for m, v in d.items()} for k, d in classification_report(rte.label, p, output_dict=True, zero_division=0).items() if k in LABELS + ["macro avg"]}
    M["review_analysis"] = {"n_samples": len(rv), "label_noise": "3% random label flips", "model_accuracy": round(accuracy_score(rte.label, pr_), 4),
                            "baseline_accuracy": round(accuracy_score(rte.label, pb_), 4), "model_report": rep(pr_), "baseline_report": rep(pb_)}
    _cm_plot(rte.label, pr_, LABELS, "Review analysis (row-normalised)", REPORT_DIR / "cm_review_analysis.png")
    ReviewAnalyzer().fit(rv).save()

    print("[6/7] ID verification: trust score + OCR ...")
    td = generate_trust_data()
    ttr, tte = train_test_split(td, test_size=.25, random_state=SEED)
    ts = TrustScorer().fit(ttr)
    M["id_verification"] = {"trust_score": ts.evaluate(tte)}
    TrustScorer().fit(td).save()
    rng_py = random.Random(SEED)
    ids = [make_synthetic_id(rng_py) for _ in range(2000)]
    bad = [i[:3] + "13" + i[5:] for i in ids[:500]] + [i[:7] + "99" + i[9:] for i in ids[:500]] + [i[:13] for i in ids[:500]] + ["1" + i[1:] for i in ids[:500]]
    M["id_verification"]["format_validation"] = {
        "valid_ids_checked": len(ids), "valid_ids_accepted": int(sum(parse_national_id(i)["valid"] for i in ids)),
        "corrupted_ids_checked": len(bad), "corrupted_ids_rejected": int(sum(not parse_national_id(i)["valid"] for i in bad)),
        "corruptions": "month=13, governorate=99, 13 digits, century=1"}
    if not fast and not ocr_available():
        print("      ! OCR benchmark skipped: no OCR engine found. Install the Tesseract program "
              "(Fedora: sudo dnf install tesseract | Debian/Ubuntu: sudo apt install tesseract-ocr | Windows: see README) "
              "or run with --fast.")
        M["id_verification"]["ocr_synthetic_cards"] = {"skipped": "no OCR engine installed on this machine"}
    elif not fast:
        n, ok, t1 = 40, 0, time.time()
        for i in range(n):
            nid = make_synthetic_id(rng_py)
            ok += ocr_national_id(render_id_card(nid, rng_py, spaced=(i % 4 == 0))).get("national_id") == nid
        M["id_verification"]["ocr_synthetic_cards"] = {"engine": "tesseract(eng, digits)", "cards": n, "exact_14_digit_match": ok,
                                                       "accuracy": round(ok / n, 3), "sec_per_image": round((time.time() - t1) / n, 2),
                                                       "caveat": "synthetic Latin-digit cards only; real photos / Arabic-Indic digits need separate validation (EasyOCR or ara traineddata)"}

    print("[7/7] Writing reports ...")
    M["profile_assistant"] = {"type": "template engine + optional LLM polish (no trained model; evaluated by unit tests)"}
    M["meta"] = {"seed": SEED, "train_seconds": round(time.time() - t0, 1), "data": "ALL SYNTHETIC - see README limitations"}
    json.dump(M, open(REPORT_DIR / "metrics.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    write_markdown(M)
    print(f"Done in {time.time() - t0:.0f}s -> {REPORT_DIR}")


def write_markdown(M):
    j, jm, cm, pe, rv, idv = M["job_classifier"], M["job_matching"]["results_same_trade_candidates"], M["company_matching"]["results_same_trade_candidates"], M["price_estimation"], M["review_analysis"], M["id_verification"]
    u = j["unseen_phrasing_split"]
    def rank_table(d):
        rows = ["| Method | NDCG@5 | Precision@3 (rel>=2) | Hit@1 (best) |", "|---|---|---|---|"]
        rows += [f"| {n} | {v['NDCG@5']} | {v['Precision@3(rel>=2)']} | {v['Hit@1(best)']} |" for n, v in d.items()]
        return "\n".join(rows)
    md = f"""# Results (auto-generated by `python -m sanaii_ai.train_all`)

> **All data is synthetic.** Scores show that each method works end-to-end and how it compares with a baseline on the
> same data; they are not claims about real-world accuracy. Replace the generators with real data when available.

## 1. Job-description classifier ({j['n_subcategories']} sub-categories, {j['n_samples']} synthetic texts)
| Test | Subcategory acc. | Category acc. |
|---|---|---|
| Random 80/20 split (hybrid model) | {j['random_split']['subcategory_accuracy']} | {j['random_split']['category_accuracy']} |
| **Unseen phrasings** - keyword baseline | {u['keyword_baseline']['subcategory_acc']} | {u['keyword_baseline']['category_acc']} |
| **Unseen phrasings** - ML text only | {u['ml_text_only']['subcategory_acc']} | {u['ml_text_only']['category_acc']} |
| **Unseen phrasings** - hybrid (ML + lexicon) | {u['hybrid_ml_plus_lexicon']['subcategory_acc']} | {u['hybrid_ml_plus_lexicon']['category_acc']} |

The unseen-phrasing split trains on 5 problem phrasings per sub-category and tests on 2 that were never seen, so it
measures generalisation rather than memorisation (the ~99% random-split score mostly reflects repeated template phrasings, so quote the unseen-phrasing rows). (The keyword lexicon was written by hand with all phrasings in view, so the
baseline and hybrid rows are slightly optimistic.) Confusion matrix: `cm_job_classifier.png`.

## 2. Smart matching - customer job -> craftsmen ({M['job_matching']['test_jobs']} held-out jobs)
{rank_table(jm)}

Only candidates of the correct trade are ranked (wrong-trade candidates are trivially filtered). Labels come from a hidden
simulated utility function, so this shows the model recovers non-linear trade-offs (urgency, distance, rating confidence,
response time) better than a fixed weighted formula. Feature importance: `importance_job_matching.png`.

## 3. Company -> craftsmen matching ({M['company_matching']['test_requests']} held-out requests)
{rank_table(cm)}

## 4. Price estimation ({pe['n_samples']} synthetic completed jobs, EGP)
| Metric | Value |
|---|---|
| Model MAE / RMSE | {pe['model_MAE_EGP']} / {pe['model_RMSE_EGP']} |
| Model MAPE | {pe['model_MAPE_%']}% |
| Baseline (per-sub-category median) MAE / MAPE | {pe['baseline_MAE_EGP(per-subcategory median)']} / {pe['baseline_MAPE_%']}% |
| 80% interval coverage (target 80) | {pe['interval_coverage_%(target 80)']}% |
| Mean interval width | {pe['mean_interval_width_EGP']} EGP |

Scatter: `price_pred_vs_actual.png`.

## 5. Review analysis (genuine / fake / abusive; {rv['n_samples']} synthetic reviews, {rv['label_noise']})
| | Accuracy | Macro-F1 |
|---|---|---|
| Rule baseline | {rv['baseline_accuracy']} | {rv['baseline_report']['macro avg']['f1-score']} |
| **Model (text + behaviour metadata)** | {rv['model_accuracy']} | {rv['model_report']['macro avg']['f1-score']} |

Confusion matrix: `cm_review_analysis.png`.

## 6. ID verification support
* National-ID format validation: {idv['format_validation']['valid_ids_accepted']}/{idv['format_validation']['valid_ids_checked']} valid synthetic IDs accepted and {idv['format_validation']['corrupted_ids_rejected']}/{idv['format_validation']['corrupted_ids_checked']} corrupted IDs rejected ({idv['format_validation']['corruptions']}). Rules: length, century, real calendar date, governorate code, age >= 18. The last digit is not validated (its algorithm is not public).
* Trust score (synthetic applications): {json.dumps(idv['trust_score'])}
"""
    if "skipped" in idv.get("ocr_synthetic_cards", {}):
        md += "* OCR benchmark: skipped in this run (no OCR engine installed).\n"
    elif "ocr_synthetic_cards" in idv:
        o = idv["ocr_synthetic_cards"]
        md += f"* OCR on {o['cards']} distorted synthetic cards: **{o['exact_14_digit_match']}/{o['cards']} exact** ({o['accuracy']}), {o['sec_per_image']} s/image on CPU. Caveat: {o['caveat']}.\n"
    md += "\n## 7. Profile assistant\nTemplate engine with optional LLM polishing; covered by unit tests (`pytest`).\n"
    (REPORT_DIR / "results.md").write_text(md, encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fast", action="store_true", help="skip OCR benchmark")
    main(ap.parse_args().fast)
