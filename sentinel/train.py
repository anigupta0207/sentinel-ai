"""Compare detectors on synthetic sessions. Export the lab Random Forest."""
import os
from config import ROOT
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestClassifier, GradientBoostingClassifier
from sklearn.neighbors import LocalOutlierFactor
from sklearn.svm import OneClassSVM
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.feature_selection import VarianceThreshold
from ml.scoring import FEATURES, prepare, clean
from sklearn.metrics import confusion_matrix, precision_recall_curve, precision_recall_fscore_support
def choose_threshold(labels, scores):
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    f1 = 2 * precision[:-1] * recall[:-1] / np.maximum(precision[:-1] + recall[:-1], 1e-12)
    return float(thresholds[np.argmax(f1)])


def evaluate(truth, predicted):
    tn, fp, fn, tp = confusion_matrix(truth, predicted, labels=[False, True]).ravel()
    p, r, f, _ = precision_recall_fscore_support(truth, predicted, average="binary", zero_division=0)
    return dict(precision=float(p), recall=float(r), f1=float(f),
                tn=int(tn), fp=int(fp), fn=int(fn), tp=int(tp))





def sessions(seed=604):
    rng = np.random.default_rng(seed)
    frames = []
    for i in range(20):
        n = 240
        ticks = np.arange(n)
        labels = np.full(n, "normal", dtype="U12")
        for start, kind in zip([35, 100, 165], rng.permutation(["delay","outage","errors"])):
            onset = start + rng.integers(0,25)
            labels[onset:onset+rng.integers(10,31)] = kind
        load = rng.uniform(20,55) + 14*np.sin(ticks/rng.uniform(8,30))
        load[5:22] += 30
        cpu = np.clip(load + rng.normal(0,6,n), 0,100)
        latency = np.maximum(1, rng.uniform(10,90) + cpu + rng.normal(0,15,n))
        latency += (labels=="delay") * rng.uniform(90,740) * rng.uniform(.65,1.35,n)
        latency[rng.random(n)<.015] += 450  # occasional benign spikes
        errors = rng.random(n) < np.where(labels=="errors",rng.uniform(.35,.95),.007)
        down = labels=="outage"
        latency[down] = np.nan
        state = np.select([down,errors,latency>=500], ["DOWN","ERROR","SLOW"], default="UP")
        frames.append(pd.DataFrame(dict(
            timestamp=pd.date_range(pd.Timestamp("2026-01-01",tz="UTC")+pd.Timedelta(hours=i),
                                    periods=n,freq="2s"),
            sample_id=[f"{i}-{t}" for t in ticks],run_id=f"run{i:02}",scenario=labels,
            cpu_pct=cpu, mem_pct=rng.uniform(35,75)+rng.normal(0,1,n),
            disk_pct=rng.uniform(30,80), latency_ms=latency, status=state,
            http_code=np.where(down,np.nan,np.where(errors,503,200)))))
    return clean(pd.concat(frames,ignore_index=True))


def score(model, frame, supervised):
    x = frame[FEATURES]
    return model.predict_proba(x)[:,1] if supervised else -model.score_samples(x)


def run():
    os.chdir(ROOT)
    folder = Path("reports/step6")
    folder.mkdir(parents=True,exist_ok=True)
    raw = sessions()
    data = prepare(raw).merge(raw[["run_id","timestamp","status"]],
                              on=["run_id","timestamp"],validate="one_to_one")
    data["fault"] = data.scenario.ne("normal")
    data.to_csv(folder/"sessions.csv",index=False)
    train, val, test = [data[data.split==name].copy() for name in ("train","validation","test")]
    assert data.groupby("run_id").split.nunique().max()==1
    # Keep six fully healthy ticks for novelty training, including benign traffic spikes.
    healthy = train[train.groupby("run_id").fault.transform(
        lambda s:s.rolling(6).sum()).eq(0)]
    candidates = [
        ("IsolationForest",False,IsolationForest(n_estimators=120,random_state=42)),
        ("OneClassSVM",False,OneClassSVM(nu=.03)),
        ("LOF",False,LocalOutlierFactor(n_neighbors=25,novelty=True)),
        ("RandomForest",True,RandomForestClassifier(n_estimators=120,min_samples_leaf=4,random_state=42)),
        ("GradientBoosting",True,GradientBoostingClassifier(n_estimators=80,max_depth=2,random_state=42))]
    trials = []
    fitted = {}
    for name, supervised, estimator in candidates:
        subset = train if supervised else healthy
        model = make_pipeline(SimpleImputer(strategy="median"),VarianceThreshold(),
                              StandardScaler(),estimator)
        model.fit(subset[FEATURES],subset.fault if supervised else None)
        scores = score(model,val,supervised)
        threshold = choose_threshold(val.fault,scores)
        keep = np.array(FEATURES)[model.steps[1][1].get_support()].tolist()
        trials.append(dict(name=name,threshold=threshold,features=",".join(keep),
                           **evaluate(val.fault,scores>=threshold)))
        fitted[name]=(model,supervised,threshold)
    best = max(trials,key=lambda row:(row["f1"],-row["fp"]))["name"]
    pd.DataFrame(trials).to_csv(folder/"validation.csv",index=False)
    results = {"Rule":evaluate(test.fault,test.status.ne("UP"))}
    for name,(model,supervised,threshold) in fitted.items():
        test[name] = score(model,test,supervised)>=threshold
        results[name] = evaluate(test.fault,test[name])
    table = pd.DataFrame(results).T
    table.to_csv(folder/"comparison.csv")
    test.to_csv(folder/"predictions.csv", index=False)
    model,supervised,threshold = fitted["RandomForest"]
    Path("artifacts").mkdir(exist_ok=True)
    joblib.dump(dict(name="RandomForest",model=model,threshold=threshold,supervised=supervised,
                     features=FEATURES,source="synthetic"),"artifacts/step6.joblib")
    print("Synthetic windows (train, validation, test):",len(train),len(val),len(test))
    print("Selected by validation F1:",best)
    print(table.round(3).to_string())
    print("Exported RandomForest for the fixed 0.35 lab policy.")


if __name__=="__main__":
    run()
