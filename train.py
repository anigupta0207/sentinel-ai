"""Fit a teaching model on independent synthetic sessions and compare detectors."""
from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.metrics import confusion_matrix, precision_recall_curve, precision_recall_fscore_support
from dataset import FEATURES, clean, prepare, simulate


def choose_threshold(labels, scores):
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    f1 = 2 * precision[:-1] * recall[:-1] / np.maximum(precision[:-1] + recall[:-1], 1e-12)
    return float(thresholds[np.argmax(f1)])


def evaluate(truth, predicted):
    tn, fp, fn, tp = confusion_matrix(truth, predicted, labels=[False, True]).ravel()
    p, r, f, _ = precision_recall_fscore_support(truth, predicted, average="binary", zero_division=0)
    return dict(precision=float(p), recall=float(r), f1=float(f),
                tn=int(tn), fp=int(fp), fn=int(fn), tp=int(tp))


def run():
    raw = clean(simulate())
    windows = prepare(raw)
    train, val, test = [windows[windows.split == name].copy() for name in ("train", "validation", "test")]
    assert train.scenario.eq("normal").all()
    model = make_pipeline(SimpleImputer(strategy="median"),
                          IsolationForest(n_estimators=200, random_state=42))
    model.fit(train[FEATURES])
    # Higher scores indicate greater unusualness. These are not probabilities.
    threshold = choose_threshold(val.scenario.ne("normal"), -model.score_samples(val[FEATURES]))
    # Only validation-normal scores set the second threshold.
    healthy_scores = -model.score_samples(val.loc[val.scenario.eq("normal"), FEATURES])
    strict = float(np.nextafter(np.quantile(healthy_scores, .99, method="higher"), np.inf))
    scores = -model.score_samples(test[FEATURES])
    test = test.merge(raw[["run_id", "timestamp", "status"]], on=["run_id","timestamp"],
                      how="left", validate="one_to_one", sort=False)
    test["score"] = scores
    test["actual"] = test.scenario.ne("normal")
    test["rule"] = test.status.ne("UP")
    test["forest"] = scores >= threshold
    test["hybrid"] = test.rule | test.forest
    test["strict_forest"] = scores >= strict
    test["strict_hybrid"] = test.rule | test.strict_forest
    methods = ["rule", "forest", "hybrid", "strict_forest", "strict_hybrid"]
    results = {name: evaluate(test.actual, test[name]) for name in methods}
    output = Path("reports/model")
    output.mkdir(parents=True, exist_ok=True)
    test.to_csv(output / "predictions.csv", index=False)
    test.groupby("scenario")[methods].agg(["size","sum"]).to_csv(output / "by_scenario.csv")
    # Fresh random draws after the initial comparison, with the same simulation design.
    extra = clean(simulate(seed=719))
    fresh = prepare(extra)
    fresh = fresh[fresh.split == "test"].merge(extra[["timestamp","run_id","status"]],
                                            on=["timestamp","run_id"], validate="one_to_one")
    fresh["score"] = -model.score_samples(fresh[FEATURES])
    fresh["rule"] = fresh.status.ne("UP")
    fresh["forest"] = fresh.score >= threshold
    fresh["hybrid"] = fresh.rule | fresh.forest
    fresh["strict_forest"] = fresh.score >= strict
    fresh["strict_hybrid"] = fresh.rule | fresh.strict_forest
    fresh.to_csv(output / "fresh_predictions.csv", index=False)
    check = {name: evaluate(fresh.scenario.ne("normal"), fresh[name]) for name in methods}
    print("Fresh simulation (seed 719)")
    print(pd.DataFrame(check).T.round(3).to_string())
    metadata = dict(source="synthetic", sklearn=sklearn.__version__, features=FEATURES,
                    threshold=threshold, strict_threshold=strict, train=len(train), validation=len(val), test=len(test),
                    constant_features=[f for f in FEATURES if train[f].nunique() == 1],
                    results=results, fresh_seed_719=check)
    (output / "metrics.json").write_text(json.dumps(metadata, indent=2))
    Path("artifacts").mkdir(exist_ok=True)
    joblib.dump({"model":model, "metadata":metadata}, "artifacts/forest.joblib")
    print("Synthetic windows:", len(train), "train |",len(val),"validation |",len(test),"test")
    print("Threshold selected on validation:",round(threshold,5))
    print(pd.DataFrame(results).T.round(3).to_string())
    print("Constant training features:", metadata["constant_features"])
    print(test.groupby("scenario")[methods].sum())
    return test


if __name__ == "__main__":
    run()
