import pandas as pd,numpy as np
from sklearn.model_selection import train_test_split
from xgboost import XGBRegressor
import shap
p='/Users/liucg/我的文件/10 学习/美赛/机器学习/01_数据与参考图/数据_20260813_原始.xlsx'; df=pd.read_excel(p)
# numeric only, fill/drop; exclude target IE and text / Unnamed code
num=df.select_dtypes(include='number').copy(); num=num.drop(columns=['IE'])
# exclude target-like GW? keep because could be feature in teacher
X=num; y=df.IE.astype(float)
xt,xv,yt,yv=train_test_split(X,y,test_size=.3,random_state=42)
for pms in [dict(n_estimators=100,max_depth=3,learning_rate=.1,subsample=.8,colsample_bytree=.8),dict(n_estimators=101,max_depth=4,learning_rate=.1021425494824389,subsample=.6871974939341186,colsample_bytree=.730044421112351,gamma=.7855416620025508,reg_alpha=.7555060174615779,reg_lambda=.5120959047056234)]:
 m=XGBRegressor(random_state=42,n_jobs=1,objective='reg:squarederror',**pms).fit(xt,yt)
 e=shap.TreeExplainer(m); inter=np.asarray(e.shap_interaction_values(xv));
 print('params',pms,'features',list(X.columns))
 for main in ['RIE','NIE','CIE']:
  i=X.columns.get_loc(main)
  print(main,'self',float(np.nanmin(inter[:,i,i])),float(np.nanmax(inter[:,i,i])), 'RF',float(np.nanmin(inter[:,i,X.columns.get_loc('RF')])),float(np.nanmax(inter[:,i,X.columns.get_loc('RF')])), 'SOE',float(np.nanmin(inter[:,i,X.columns.get_loc('SOE')])),float(np.nanmax(inter[:,i,X.columns.get_loc('SOE')])), 'HPF',float(np.nanmin(inter[:,i,X.columns.get_loc('HPF')])),float(np.nanmax(inter[:,i,X.columns.get_loc('HPF')])))
