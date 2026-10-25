import pandas as pd, numpy as np
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier
import shap
p='/Users/liucg/我的文件/10 学习/美赛/机器学习/01_数据与参考图/数据_20260813_原始.xlsx'
df=pd.read_excel(p,usecols=['RIE','NIE','CIE','SOE','RF','HPF','GW']).dropna().reset_index(drop=True)
X=df[['RIE','NIE','CIE','SOE','RF','HPF']].astype(float); y=df.GW.astype(int)
Xt,Xv,yt,yv=train_test_split(X,y,test_size=.3,random_state=42,stratify=y)
params=dict(colsample_bytree=0.730044421112351,gamma=0.7855416620025508,learning_rate=0.1021425494824389,max_depth=4,n_estimators=101,reg_alpha=0.7555060174615779,reg_lambda=0.5120959047056234,subsample=0.6871974939341186)
for fit_name,fitX,fitY in [('all',X,y),('train',Xt,yt)]:
 m=XGBClassifier(random_state=42,n_jobs=1,eval_metric='logloss',objective='binary:logistic',**params).fit(fitX,fitY)
 e=shap.TreeExplainer(m)
 sv=np.asarray(e.shap_values(Xv)); inter=np.asarray(e.shap_interaction_values(Xv))
 print(fit_name,'sv shape',sv.shape,'sv ranges',[(v,float(np.nanmin(sv[:,i])),float(np.nanmax(sv[:,i]))) for i,v in enumerate(X.columns[:3])])
 print(fit_name,'int ranges',[(v,float(np.nanmin(inter[:,i,j])),float(np.nanmax(inter[:,i,j]))) for i,v in enumerate(X.columns[:3]) for j in [i]])
 # probability output model
 try:
  ep=shap.TreeExplainer(m,model_output='probability',feature_perturbation='interventional')
  svp=np.asarray(ep.shap_values(Xv)); print(fit_name,'prob sv',[(v,float(np.nanmin(svp[:,i])),float(np.nanmax(svp[:,i]))) for i,v in enumerate(X.columns[:3])])
 except Exception as e: print('prob err',e)
