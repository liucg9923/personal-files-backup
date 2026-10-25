import pandas as pd,numpy as np,shap
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier
p='/Users/liucg/我的文件/10 学习/美赛/机器学习/01_数据与参考图/数据_20260813_原始.xlsx'
df=pd.read_excel(p,usecols=['RIE','NIE','CIE','SOE','RF','HPF','GW']).dropna(); X=df.iloc[:,:6].astype(float); y=df.GW.astype(int); _,Xv,_,_=train_test_split(X,y,test_size=.3,random_state=42,stratify=y)
par=dict(colsample_bytree=.730044421112351,gamma=.7855416620025508,learning_rate=.1021425494824389,max_depth=4,n_estimators=101,reg_alpha=.7555060174615779,reg_lambda=.5120959047056234,subsample=.6871974939341186)
m=XGBClassifier(random_state=42,n_jobs=1,eval_metric='logloss',objective='binary:logistic',**par).fit(X,y)
for kwargs in [dict(model_output='raw'),dict(model_output='probability',feature_perturbation='interventional',data=X.sample(100,random_state=1))]:
 try:
  z=np.asarray(shap.TreeExplainer(m,**kwargs).shap_interaction_values(Xv)); print(kwargs.keys(),z[:,0,4].min(),z[:,0,4].max(),z[:,1,4].min(),z[:,1,4].max())
 except Exception as e: print('ERR',e)
