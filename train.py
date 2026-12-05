"""Offline time-split evaluation. Never export row-level predictions."""
import json
import os
from pathlib import Path
import numpy as np
import pandas as pd
import psycopg
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, confusion_matrix, precision_recall_curve
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

with psycopg.connect(os.environ["DATABASE_URL"]) as db:
    frame = pd.DataFrame(db.execute("""
        select state,purchased,promised-purchased::date,delivered,
               (delivered::date>promised)::int
        from olist.orders
        where status='delivered' and delivered is not null
        order by purchased,order_id
    """).fetchall(), columns=["state","placed","lead","arrival","target"])

t = frame.placed
train = (t < "2018-01-01") & (frame.arrival < "2018-01-01")
valid = (t >= "2018-01-01") & (t < "2018-04-01") & (frame.arrival < "2018-04-01")
test = (t >= "2018-04-01") & (t < "2018-09-01")
# Only fields assumed visible at checkout. Fit the state vocabulary on training data.
features = pd.DataFrame(dict(lead=frame.lead, month=t.dt.month, weekday=t.dt.dayofweek, hour=t.dt.hour))
for state in sorted(frame.state[train].unique()):
    features[state] = (frame.state == state).astype(int)
y = frame.target
report = {"train":int(train.sum()),"validation":int(valid.sum()),"test":int(test.sum()),
          "late":int(y[test].sum()),"models":{}}
for name, model in [
    ("Logistic regression", make_pipeline(StandardScaler(), LogisticRegression(max_iter=500))),
    ("Boosted trees", HistGradientBoostingClassifier(max_iter=130, max_leaf_nodes=15,
                                                      early_stopping=False, random_state=42))
]:
    model.fit(features[train], y[train])
    val = model.predict_proba(features[valid])[:,1]
    p,r,thresholds = precision_recall_curve(y[valid], val)
    threshold = thresholds[np.argmax((2*p*r/(p+r+1e-12))[:-1])]
    scores = model.predict_proba(features[test])[:,1]
    tn,fp,fn,tp = confusion_matrix(y[test],scores>=threshold).ravel().tolist()
    report["models"][name] = dict(threshold=float(threshold),tp=tp,fp=fp,fn=fn,tn=tn,
        precision=tp/max(tp+fp,1),recall=tp/(tp+fn),average_precision=float(average_precision_score(y[test],scores)))
print(report)
Path("metrics.json").write_text(json.dumps(report,indent=2),encoding="utf8")
