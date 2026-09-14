import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os

# 设置中文显示
plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False

# 1. 加载数据
data_dir = r'g:\A.lsit\08.建模\校赛\数据'
output_dir = r'g:\A.lsit\08.建模\校赛\问题1'

# 附表 1: 路网信息
df_road = pd.read_csv(os.path.join(data_dir, '附表 1.csv'), skiprows=1)
# 附表 2: 降雨数据
df_rain = pd.read_csv(os.path.join(data_dir, '附表 2.csv'), skiprows=1)
# 附表 3: 规则
# 附表 4: 观测积水
df_obs = pd.read_csv(os.path.join(data_dir, '附表 4.csv'), skiprows=1)

# 清洗降雨数据
time_steps = [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60]
rainfall_per_step = df_rain.iloc[0, 1:13].astype(float).values
cum_rainfall = df_rain.iloc[1, 1:13].astype(float).values

# 清洗观测数据
df_obs = df_obs.iloc[:8, :5] # 只取前8行路段和前5列(路段, 15, 30, 45, 60)
df_obs.columns = ['路段编号', '15', '30', '45', '60']
df_obs[['15', '30', '45', '60']] = df_obs[['15', '30', '45', '60']].astype(float)

# 2. 建模求解
# 模型: h(t) = max(0, h(t-1) + a * P(t) - b * D)
# 我们使用最小二乘法拟合每个路段的 a 和 b

results = []
roads = df_road['路段编号'].tolist()

for i, road_id in enumerate(roads):
    # 获取该路段的排水能力
    drainage_cap = df_road.loc[df_road['路段编号'] == road_id, '设计排水能力 (L/s)'].values[0]
    
    # 观测值
    obs_times = [15, 30, 45, 60]
    obs_h = df_obs.loc[df_obs['路段编号'] == road_id, ['15', '30', '45', '60']].values[0]
    
    # 构建拟合矩阵
    # h(15) = a * sum(P_1..3) - b * D * 3
    # h(30) = a * sum(P_1..6) - b * D * 6
    # ...
    X = []
    y = obs_h
    for t in obs_times:
        idx = t // 5
        sum_p = np.sum(rainfall_per_step[:idx])
        num_steps = idx
        X.append([sum_p, -drainage_cap * num_steps])
    
    X = np.array(X)
    # 最小二乘法求解 [a, b]
    # 约束 a > 0, b > 0 (简单起见先直接求)
    beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    a_i, b_i = beta
    
    # 确保系数合理 (如果出现负数则修正)
    a_i = max(a_i, 0.1) # 降雨贡献系数
    b_i = max(b_i, 0.0) # 排水效率系数
    
    # 生成 5-60 分钟的序列
    h_seq = []
    curr_h = 0
    for j in range(len(time_steps)):
        delta_h = a_i * rainfall_per_step[j] - b_i * drainage_cap
        curr_h = max(0, curr_h + delta_h)
        h_seq.append(curr_h)
    
    # 计算通行能力系数和安全度
    # 规则:
    # h < 5: 1.0, 1.0
    # 5 <= h < 10: 0.8, 0.9
    # 10 <= h < 20: 0.4, 0.6
    # 20 <= h < 30: 0.1, 0.2
    # h >= 30: 0, 0
    
    for t_idx, t in enumerate(time_steps):
        h = h_seq[t_idx]
        if h < 5:
            cap, safe = 1.0, 1.0
        elif h < 10:
            cap, safe = 0.8, 0.9
        elif h < 20:
            cap, safe = 0.4, 0.6
        elif h < 30:
            cap, safe = 0.1, 0.2
        else:
            cap, safe = 0.0, 0.0
            
        results.append({
            '路段编号': road_id,
            '时间 (min)': t,
            '积水深度 (cm)': round(h, 2),
            '通行能力系数': cap,
            '安全度': safe
        })

# 3. 保存结果
df_res = pd.DataFrame(results)
df_res.to_csv(os.path.join(output_dir, '问题1结果.csv'), index=False, encoding='utf-8-sig')

# 4. 可视化
fig, axes = plt.subplots(2, 2, figsize=(15, 12))
fig.suptitle('城市路网积水动态演化模型分析', fontsize=20)

# 子图 1: 降雨过程
axes[0, 0].bar(time_steps, rainfall_per_step, width=4, color='skyblue', label='时段雨量')
axes[0, 0].plot(time_steps, cum_rainfall, color='blue', marker='o', label='累计雨量')
axes[0, 0].set_title('极端降雨过程 (65mm/h)', fontsize=14)
axes[0, 0].set_xlabel('时间 (min)')
axes[0, 0].set_ylabel('雨量 (mm)')
axes[0, 0].legend()
axes[0, 0].grid(True, linestyle='--', alpha=0.7)

# 子图 2: 典型路段积水深度变化
selected_roads = ['L1', 'L2', 'L5', 'L8']
for road_id in selected_roads:
    road_data = df_res[df_res['路段编号'] == road_id]
    axes[0, 1].plot(road_data['时间 (min)'], road_data['积水深度 (cm)'], marker='s', label=f'路段 {road_id}')
axes[0, 1].axhline(y=30, color='red', linestyle='--', label='封闭阈值(30cm)')
axes[0, 1].set_title('典型路段积水深度演化', fontsize=14)
axes[0, 1].set_xlabel('时间 (min)')
axes[0, 1].set_ylabel('积水深度 (cm)')
axes[0, 1].legend()
axes[0, 1].grid(True, linestyle='--', alpha=0.7)

# 子图 3: 通行能力随时间的变化
for road_id in selected_roads:
    road_data = df_res[df_res['路段编号'] == road_id]
    axes[1, 0].step(road_data['时间 (min)'], road_data['通行能力系数'], where='post', label=f'路段 {road_id}')
axes[1, 0].set_title('路段通行能力系数动态变化', fontsize=14)
axes[1, 0].set_xlabel('时间 (min)')
axes[1, 0].set_ylabel('通行能力系数')
axes[1, 0].set_ylim(-0.1, 1.1)
axes[1, 0].legend()
axes[1, 0].grid(True, linestyle='--', alpha=0.7)

# 子图 4: 60分钟时刻全路网安全度热力图 (柱状图模拟)
last_safe = df_res[df_res['时间 (min)'] == 60]
axes[1, 1].bar(last_safe['路段编号'], last_safe['安全度'], color='orange')
axes[1, 1].set_title('60分钟时刻各路段安全度评分', fontsize=14)
axes[1, 1].set_xlabel('路段编号')
axes[1, 1].set_ylabel('安全度评分')
axes[1, 1].set_ylim(0, 1.1)
axes[1, 1].grid(True, axis='y', linestyle='--', alpha=0.7)

plt.tight_layout(rect=[0, 0.03, 1, 0.95])
plt.savefig(os.path.join(output_dir, '积水动态演化分析.png'), dpi=300)
print(f"Results saved to {output_dir}")
