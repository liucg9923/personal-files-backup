# =========================================================================================
# ====================================== 1. 环境设置 =======================================
# =========================================================================================
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
from mpl_toolkits.axes_grid1.inset_locator import inset_axes
from scipy.stats import linregress
from sklearn.metrics import r2_score
from sklearn.metrics import root_mean_squared_error
plt.rcParams['font.family'] = 'serif'
plt.rcParams['font.serif'] = ['Times New Roman']
plt.rcParams['mathtext.fontset'] = 'stix'
import matplotlib
matplotlib.rcParams['pdf.fonttype'] = 42
matplotlib.rcParams['ps.fonttype'] = 42
# =========================================================================================
# ======================================2.颜色库=======================================
# =========================================================================================
COLOR_SCHEMES = {
    1: 'viridis',
    2: 'plasma',
    3: 'inferno',
    4: 'magma',
    5: 'cividis',
    6: 'turbo',
    7: 'cubehelix',
    8: 'ocean',
    9: 'gnuplot',
    10: 'gnuplot2',
    11: 'YlGnBu',
    12: 'YlOrRd',
    13: 'PuBuGn',
    14: 'BuPu',
    15: 'YlGn',
    16: 'coolwarm',
    17: 'bwr',
    18: 'seismic',
    19: 'twilight',
    20: 'hsv',
    21: 'jet',
    22: 'nipy_spectral',
    23: 'gist_ncar',
    24: 'gist_rainbow',
    25: 'terrain',
    26: 'gist_earth',
    27: 'CMRmap',
    28: 'brg',
    29: 'rainbow',
    30: 'gist_stern',
    31: 'flag',
    32: 'prism',
    33: 'Spectral',
    34: 'RdYlGn',
    35: 'RdYlBu',
    36: 'RdGy',
    37: 'RdBu',
    38: 'PuOr',
    39: 'PRGn',
    40: 'PiYG',
    41: 'BrBG',
    42: 'PuRd',
    43: 'RdPu',
    44: 'OrRd',
    45: 'PuBu',
    46: 'GnBu',
    47: 'Greens',
    48: 'Blues',
    49: 'Purples',
    50: 'Reds',
    51: 'Oranges',
    52: 'Greys',
    53: 'bone',
    54: 'pink',
    55: 'spring',
    56: 'summer',
    57: 'autumn',
    58: 'winter',
    59: 'cool',
    60: 'Wistia'
}
SCHEME_ID = 666 #使用的颜色方案
cmap_name = COLOR_SCHEMES.get(SCHEME_ID, 'viridis')  #获取配色方案
# =========================================================================================
# ======================================3.绘图函数=======================================
# =========================================================================================
def plot_yield_hexbin(x, y):
    #进行线性回归，获取斜率、截距、相关系数、p值等
    slope, intercept, r_value, p_value, std_err = linregress(x, y)
    y_pred_fit = slope * x + intercept  #使用计算出的斜率和截距，计算出对应的线性回归预测值

    r_squared = r2_score(y, y_pred_fit)  #计算R2
    rmse = root_mean_squared_error(y, y_pred_fit)  #计算RMSE
    rrmse = (rmse / np.mean(y)) * 100  # 计算RRMSE
    # 创建画布
    fig, ax = plt.subplots(figsize=(6, 6), dpi=300)
    # 调用 hexbin 绘制六边形二维直方图，传入 x 数据
    hb = ax.hexbin(x,  #x
                   y,  #y
                   gridsize=40,  #x方向上的六边形网格数
                   cmap=cmap_name,  #颜色
                   mincnt=1,  #设置仅绘制包含数据点数量大于或等于1的六边形
                   edgecolors='none')  #边框颜色
    #1:1参考线
    ax.plot([2, 10],  #x
            [2, 10],  #y
            'k--',  #样式
            linewidth=2.5,  #线宽
            zorder=2)  #层
    #生成均匀分布的数值，用于平滑绘制拟合线
    x_line = np.linspace(min(x), max(x), 100)
    #绘制线性拟合线
    ax.plot(x_line,  #x
            slope * x_line + intercept,  #y
            'r-',  #样式
            linewidth=2.5,  #线宽
            zorder=3)  #层

    ax.set_xlim(1.5, 10.5)  #x范围
    ax.set_ylim(1.5, 10.5)  #y范围

    ticks = [2, 4, 6, 8, 10]  #刻度位置
    ax.set_xticks(ticks)  #应用到x轴
    ax.set_yticks(ticks)  #应用到y轴
    ax.set_xticklabels(ticks, fontweight='bold')  #加粗字体
    ax.set_yticklabels(ticks, fontweight='bold')  #加粗字体
    # x轴标题
    ax.set_xlabel('UAV upscaled yield (t/ha)', fontsize=20, fontweight='bold')
    #y轴标题
    ax.set_ylabel('Predicted Yield (t/ha)', fontsize=20, fontweight='bold')
    #设置刻度线和刻度标签的参数
    ax.tick_params(axis='both',  #作用于x轴和y轴
                   which='major',  #主刻度
                   labelsize=18,  #字体大小
                   direction='out',  #朝外
                   width=2,  #粗细
                   length=4,  #长短
                   top=False,  #关闭顶部坐标轴的刻度线显示
                   right=False)  #关闭右侧坐标轴的刻度线显示
    #设置边框
    for spine in ax.spines.values():
        spine.set_linewidth(2)
    #R2图例
    ax.text(2.3,  #x
            9.4,  #y
            rf'$\mathbf{{R^2 = {r_squared:.2f}}}$',  #文本
            fontsize=14)  #大小
    #RMSE
    ax.text(2.3, 8.6, rf'RMSE = {rmse:.2f}', fontsize=14, fontweight='bold')
    #RRMSE
    ax.text(2.3, 7.8, rf'RRMSE = {rrmse:.2f}', fontsize=14, fontweight='bold')
    #子图编号
    ax.text(5.5, 9.0, '(E)', fontsize=22, fontweight='bold')
    #内嵌坐标轴，用来放置颜色条
    cbaxes = inset_axes(ax,  #轴
                        width="8%",  #宽度
                        height="35%",  #高度
                        loc='lower right',  #位置
                        borderpad=2.5)  #内边距
    #创建颜色条
    cb = fig.colorbar(hb,  #六边形分箱图对象
                      cax=cbaxes,  #坐标轴
                      orientation='vertical')  #垂直

    cb.ax.set_title('Count',  #标题
                    fontsize=12,  #字体大小
                    fontweight='bold',  #加粗
                    pad=8)  #颜色条标题与颜色条本身之间的间距

    cb.ax.tick_params(labelsize=10,  #标签字体大小
                      width=1.5,  #刻度线的粗细
                      length=5,  #刻度线的长度
                      direction='in',  #朝向
                      color='white',  #颜色
                      left=True,  # 左侧的刻度线
                      right=True,  # 右侧的刻度线
                      labelleft=False,  # 左侧的刻度数字标签
                      labelright=True)  # 右侧的刻度数字标签
    plt.setp(cb.ax.get_yticklabels(), fontweight='bold')  #加粗
    cb.outline.set_visible(False)  #隐藏边框线
    #保存
    plt.savefig(fr'E:\公众号素材\20260220-拟合散点图\plot_result_{SCHEME_ID}.png', dpi=150, format='png', bbox_inches='tight')
    plt.savefig(fr'E:\公众号素材\20260220-拟合散点图\plot_result_{SCHEME_ID}.pdf', dpi=150, format='pdf', bbox_inches='tight')
# =========================================================================================
# ======================================4.执行部分======================================
# =========================================================================================
if __name__ == '__main__':
    excel_path = r'/Users/liucg/我的文件/10 学习/美赛/美赛 Python 文件/simulated_data.xlsx'  #文件的路径
    df = pd.read_excel(excel_path)  #读取

    x_data = df['UAV upscaled yield (t/ha)']  #提取数据
    y_data = df['Predicted Yield (t/ha)'] #提取数据
    # 调用绘图函数
    plot_yield_hexbin(x_data, y_data)