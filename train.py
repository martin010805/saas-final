import os,json,hashlib
import numpy as np
import pandas as pd
import mlflow,mlflow.sklearn
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error
from core import FIELDS
rng=np.random.default_rng(42); n=2500
x=pd.DataFrame(dict(duration=rng.integers(8,91,n),cuts=rng.integers(0,100,n),subtitles=rng.integers(0,2,n),hook=rng.integers(0,3,n),historical=rng.uniform(20,85,n)))
y=np.clip(.65*x.historical+20+5*x.subtitles+4*(x.hook==1)+3*(x.hook==2)-.012*(x.duration-30)**2-.004*(x.cuts-45)**2+rng.normal(0,6,n),0,100)
x['target']=y
os.makedirs('/data',exist_ok=True); path='/data/synthetic.csv'; x.to_csv(path,index=False)
a,b,c,d=train_test_split(x[FIELDS],y,test_size=.25,random_state=42)
m=RandomForestRegressor(n_estimators=100,min_samples_leaf=5,random_state=42).fit(a,c)
mlflow.set_tracking_uri(os.environ['MLFLOW_TRACKING_URI']); mlflow.set_experiment('cynelle-synthetic')
with mlflow.start_run():
 mlflow.log_params(m.get_params()); mlflow.log_param('dataset_sha256',hashlib.sha256(open(path,'rb').read()).hexdigest()); mlflow.log_param('synthetic',True)
 metrics={'mae':mean_absolute_error(d,m.predict(b)),'baseline_mae':mean_absolute_error(d,b.historical)}; mlflow.log_metrics(metrics); mlflow.log_artifact(path)
 info=mlflow.sklearn.log_model(m,'model',registered_model_name='Cynelle'); version=info.registered_model_version
 mlflow.tracking.MlflowClient().set_registered_model_alias('Cynelle','champion',version)
 json.dump({'version':version,'metrics':metrics,'reference':{k:{'mean':float(a[k].mean()),'std':float(a[k].std())} for k in FIELDS}},open('/data/model.json','w'))
