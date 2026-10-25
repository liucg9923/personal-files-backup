import pandas as pd,numpy as np
from sklearn.model_selection import train_test_split
from xgboost import XGBRegressor
import shap
p='/Users/liucg/我的文件/10 学习/美赛/机器学习/01_数据与参考图/数据_20260813_原始.xlsx'; df=pd.read_excel(p,usecols=['RIE','NIE','CIE','SOE','RF','HPF','IE']).dropna(); X=df[['RIE','NIE','CIE','SOE','RF','HPF']].astype(float); y=df.IE.astype(float); Xt,Xv,yt,yv=train_test_split(X,y,test_size=.3,random_state=42)
for params in [dict(n_estimators=100,max_depth=3,learning_rate=.1,subsample=.8,colsample_bytree=.8),dict(n_estimators=101,max_depth=4,learning_rate=.1021425494824389,subsample=.6871974939341186,colsample_bytree=.730044421112351,gamma=.7855416620025508,reg_alpha=.7555060174615779,reg_lambda=.5120959047056234)]:
 m=XGBRegressor(random_state=42,n_jobs=1,objective='reg:squarederror',**params).fit(Xt,yt)
 e=shap.TreeExplainer(m); inter=np.asarray(e.shap_interaction_values(Xv)); sv=np.asarray(e.shap_values(Xv));
 print('params',params)
 print('int ranges',[(v, float(np.nanmin(inter[:,i,i])),float(np.nanmax(inter[:,i,i]))) for i,v in enumerate(X.columns[:3])])
 print('pair ranges',[(v, float(np.nanmin(inter[:,i,X.columns.get_loc('RF')])),float(np.nanmax(inter[:,i,X.columns.get_loc('RF')]))) for i,v in enumerate(X.columns[:3])])
 print('sv ranges',[(v, float(np.nanmin(sv[:,i])),float(np.nanmax(sv[:,i]))) for i,v in enumerate(X.columns[:3])])
