from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from datetime import datetime
from pathlib import Path
import json


# ============================================================
# 配置
# ============================================================

RANDOM_ORG_URL = (
    "https://www.random.org/integers/"
    "?num=6"
    "&min=0"
    "&max=15"
    "&col=1"
    "&base=10"
    "&format=plain"
    "&rnd=new"
)

# RANDOM.ORG 官方建议自动客户端在 User-Agent 中留下联系信息。
# 个人实验不填也能运行；如果以后长期使用，可以改成自己的邮箱。
USER_AGENT = "YiJing-TRNG/1.0 personal-educational-use"

# 自动保存每一次起卦记录
HISTORY_FILE = Path.home() / "yijing_history.jsonl"


# ============================================================
# 1. 从 RANDOM.ORG 获取真随机数
# ============================================================

def get_true_random_numbers():
    """
    一次请求 6 个 [0,15] 的均匀随机整数。
    不提供任何本地伪随机 fallback：
    RANDOM.ORG 失败，本次起卦直接失败。
    """

    request = Request(
        RANDOM_ORG_URL,
        headers={
            "User-Agent": USER_AGENT
        }
    )

    try:
        # RANDOM.ORG 对自动客户端建议使用较长 timeout
        with urlopen(request, timeout=180) as response:
            text = response.read().decode("utf-8").strip()

    except HTTPError as e:
        raise RuntimeError(
            f"RANDOM.ORG 返回 HTTP 错误：{e.code} {e.reason}"
        )

    except URLError as e:
        raise RuntimeError(
            f"无法连接 RANDOM.ORG：{e.reason}"
        )

    except TimeoutError:
        raise RuntimeError(
            "连接 RANDOM.ORG 超时"
        )

    if text.startswith("Error:"):
        raise RuntimeError(
            f"RANDOM.ORG 返回错误：{text}"
        )

    try:
        numbers = [int(x) for x in text.split()]
    except ValueError:
        raise RuntimeError(
            "RANDOM.ORG 返回了无法解析的数据"
        )

    if len(numbers) != 6:
        raise RuntimeError(
            f"应返回 6 个随机数，实际得到 {len(numbers)} 个"
        )

    if not all(0 <= n <= 15 for n in numbers):
        raise RuntimeError(
            "服务器返回的数据不在 0~15 范围内"
        )

    return numbers


# ============================================================
# 2. 0~15 映射到 6 / 7 / 8 / 9
#
# 我们采用前面讨论的传统蓍草概率模型：
#
#   6 : 7 : 8 : 9
#   1 : 5 : 7 : 3
#
# 16 个等概率数字：
#
#   0       -> 6
#   1~5     -> 7
#   6~12    -> 8
#   13~15   -> 9
# ============================================================

def random_to_yao(n):
    if n == 0:
        return 6

    if 1 <= n <= 5:
        return 7

    if 6 <= n <= 12:
        return 8

    return 9


def yao_description(yao):
    table = {
        6: "老阴　阴 → 阳",
        7: "少阳　阳 → 阳",
        8: "少阴　阴 → 阴",
        9: "老阳　阳 → 阴",
    }

    return table[yao]


# ============================================================
# 3. 把爻转换成阴阳 bit
#
# 阳 = 1
# 阴 = 0
#
# 数组顺序始终：
#
# 初爻 → 二爻 → 三爻 → 四爻 → 五爻 → 上爻
#
# 即：从下往上
# ============================================================

def original_bit(yao):
    if yao in (7, 9):
        return 1

    return 0


def changed_bit(yao):
    if yao == 6:
        return 1      # 老阴 -> 阳

    if yao == 7:
        return 1      # 少阳不变

    if yao == 8:
        return 0      # 少阴不变

    return 0          # 老阳 -> 阴


# ============================================================
# 4. 八卦
#
# tuple 仍然全部按照“从下往上”
#
# 例如：
#
# 乾 = 阳 阳 阳 = (1,1,1)
# 震 = 阳 阴 阴 = (1,0,0)
# ============================================================

TRIGRAMS = {

    (1, 1, 1): {
        "name": "乾",
        "nature": "天",
        "symbol": "☰"
    },

    (1, 1, 0): {
        "name": "兑",
        "nature": "泽",
        "symbol": "☱"
    },

    (1, 0, 1): {
        "name": "离",
        "nature": "火",
        "symbol": "☲"
    },

    (1, 0, 0): {
        "name": "震",
        "nature": "雷",
        "symbol": "☳"
    },

    (0, 1, 1): {
        "name": "巽",
        "nature": "风",
        "symbol": "☴"
    },

    (0, 1, 0): {
        "name": "坎",
        "nature": "水",
        "symbol": "☵"
    },

    (0, 0, 1): {
        "name": "艮",
        "nature": "山",
        "symbol": "☶"
    },

    (0, 0, 0): {
        "name": "坤",
        "nature": "地",
        "symbol": "☷"
    },
}


# ============================================================
# 5. 六十四卦
#
# 第一层：上卦
# 第二层：下卦
#
# value:
#
#     (文王卦序, 卦名)
# ============================================================

HEXAGRAMS = {

    "乾": {
        "乾": (1, "乾"),
        "兑": (10, "履"),
        "离": (13, "同人"),
        "震": (25, "无妄"),
        "巽": (44, "姤"),
        "坎": (6, "讼"),
        "艮": (33, "遁"),
        "坤": (12, "否"),
    },

    "兑": {
        "乾": (43, "夬"),
        "兑": (58, "兑"),
        "离": (49, "革"),
        "震": (17, "随"),
        "巽": (28, "大过"),
        "坎": (47, "困"),
        "艮": (31, "咸"),
        "坤": (45, "萃"),
    },

    "离": {
        "乾": (14, "大有"),
        "兑": (38, "睽"),
        "离": (30, "离"),
        "震": (21, "噬嗑"),
        "巽": (50, "鼎"),
        "坎": (64, "未济"),
        "艮": (56, "旅"),
        "坤": (35, "晋"),
    },

    "震": {
        "乾": (34, "大壮"),
        "兑": (54, "归妹"),
        "离": (55, "丰"),
        "震": (51, "震"),
        "巽": (32, "恒"),
        "坎": (40, "解"),
        "艮": (62, "小过"),
        "坤": (16, "豫"),
    },

    "巽": {
        "乾": (9, "小畜"),
        "兑": (61, "中孚"),
        "离": (37, "家人"),
        "震": (42, "益"),
        "巽": (57, "巽"),
        "坎": (59, "涣"),
        "艮": (53, "渐"),
        "坤": (20, "观"),
    },

    "坎": {
        "乾": (5, "需"),
        "兑": (60, "节"),
        "离": (63, "既济"),
        "震": (3, "屯"),
        "巽": (48, "井"),
        "坎": (29, "坎"),
        "艮": (39, "蹇"),
        "坤": (8, "比"),
    },

    "艮": {
        "乾": (26, "大畜"),
        "兑": (41, "损"),
        "离": (22, "贲"),
        "震": (27, "颐"),
        "巽": (18, "蛊"),
        "坎": (4, "蒙"),
        "艮": (52, "艮"),
        "坤": (23, "剥"),
    },

    "坤": {
        "乾": (11, "泰"),
        "兑": (19, "临"),
        "离": (36, "明夷"),
        "震": (24, "复"),
        "巽": (46, "升"),
        "坎": (7, "师"),
        "艮": (15, "谦"),
        "坤": (2, "坤"),
    },
}


PURE_HEXAGRAM_NAMES = {
    "乾": "乾为天",
    "兑": "兑为泽",
    "离": "离为火",
    "震": "震为雷",
    "巽": "巽为风",
    "坎": "坎为水",
    "艮": "艮为山",
    "坤": "坤为地",
}


# ============================================================
# 6. 识别一个六爻卦
# ============================================================

def identify_hexagram(bits):

    if len(bits) != 6:
        raise ValueError("六爻卦必须恰好包含 6 根爻")

    # 初、二、三爻 = 下卦
    lower_pattern = tuple(bits[0:3])

    # 四、五、上爻 = 上卦
    upper_pattern = tuple(bits[3:6])

    lower = TRIGRAMS[lower_pattern]
    upper = TRIGRAMS[upper_pattern]

    number, short_name = HEXAGRAMS[
        upper["name"]
    ][
        lower["name"]
    ]

    if upper["name"] == lower["name"]:

        full_name = PURE_HEXAGRAM_NAMES[
            upper["name"]
        ]

    else:

        full_name = (
            upper["nature"]
            + lower["nature"]
            + short_name
        )

    # Unicode 六十四卦字符按照文王卦序排列
    unicode_symbol = chr(
        0x4DC0 + number - 1
    )

    return {
        "number": number,
        "short_name": short_name,
        "full_name": full_name,
        "symbol": unicode_symbol,
        "upper": upper,
        "lower": lower,
    }


# ============================================================
# 7. 爻名称
#
# 阳爻称“九”
# 阴爻称“六”
#
# 第1位：
# 初九 / 初六
#
# 第6位：
# 上九 / 上六
# ============================================================

def line_title(position, yao):

    is_yang = original_bit(yao) == 1

    if position == 1:
        return "初九" if is_yang else "初六"

    if position == 6:
        return "上九" if is_yang else "上六"

    chinese_position = {
        2: "二",
        3: "三",
        4: "四",
        5: "五",
    }

    prefix = "九" if is_yang else "六"

    return (
        prefix
        + chinese_position[position]
    )


# ============================================================
# 8. 画爻
# ============================================================

def draw_line(bit):

    if bit == 1:
        return "━━━━━━━━━━"

    return "━━━━  ━━━━"


def moving_marker(yao):

    if yao == 6:
        return " ×"

    if yao == 9:
        return " ○"

    return ""


def print_hexagram(bits, yaos=None):

    # 屏幕显示必须从上爻往初爻打印
    for index in range(5, -1, -1):

        position = index + 1

        bit = bits[index]

        line = draw_line(bit)

        if yaos is None:
            print(
                f"{position}  {line}"
            )

        else:
            yao = yaos[index]

            title = line_title(
                position,
                yao
            )

            marker = moving_marker(
                yao
            )

            print(
                f"{title:<2}  "
                f"{line}"
                f"{marker}"
            )


# ============================================================
# 9. 保存起卦记录
# ============================================================

def save_history(record):

    with open(
        HISTORY_FILE,
        "a",
        encoding="utf-8"
    ) as f:

        f.write(
            json.dumps(
                record,
                ensure_ascii=False
            )
        )

        f.write("\n")


# ============================================================
# 10. 完整起卦
# ============================================================

def cast():

    print()
    print("==============================================")
    print("      RANDOM.ORG 真随机《周易》起卦器")
    print("==============================================")
    print()

    question = input(
        "请输入你此次想问的问题（可直接回车跳过）：\n> "
    ).strip()

    print()
    print("正在从 RANDOM.ORG 获取一组新的物理随机数据……")
    print()

    raw = get_true_random_numbers()

    yaos = [
        random_to_yao(n)
        for n in raw
    ]

    original_bits = [
        original_bit(y)
        for y in yaos
    ]

    transformed_bits = [
        changed_bit(y)
        for y in yaos
    ]

    original = identify_hexagram(
        original_bits
    )

    transformed = identify_hexagram(
        transformed_bits
    )

    moving_positions = [
        i
        for i, yao in enumerate(
            yaos,
            start=1
        )
        if yao in (6, 9)
    ]

    moving_titles = [
        line_title(
            position,
            yaos[position - 1]
        )
        for position in moving_positions
    ]

    now = datetime.now().astimezone()


    # --------------------------------------------------------
    # 起卦基本信息
    # --------------------------------------------------------

    print("==============================================")
    print("                 起卦信息")
    print("==============================================")
    print()

    print(
        "时间：",
        now.strftime(
            "%Y-%m-%d %H:%M:%S %Z"
        )
    )

    if question:
        print(
            "所问：",
            question
        )

    print(
        "随机源：RANDOM.ORG atmospheric noise"
    )

    print(
        "随机模式：rnd=new"
    )

    print()


    # --------------------------------------------------------
    # 原始随机数据
    # --------------------------------------------------------

    print("============== 原始随机数据 ==============")
    print()

    print(
        "随机整数（自下而上）：",
        raw
    )

    print(
        "爻值    （自下而上）：",
        yaos
    )

    print()

    print(
        "映射规则："
        "0→6，1~5→7，6~12→8，13~15→9"
    )

    print(
        "概率比例："
        "6 : 7 : 8 : 9 = 1 : 5 : 7 : 3"
    )

    print()


    # --------------------------------------------------------
    # 六爻详情
    # --------------------------------------------------------

    print("============== 六爻详情 ==============")
    print()

    for position in range(1, 7):

        n = raw[position - 1]
        yao = yaos[position - 1]

        title = line_title(
            position,
            yao
        )

        moving = (
            "　← 动爻"
            if yao in (6, 9)
            else ""
        )

        print(
            f"第{position}爻："
            f"{n:2d}"
            f" → {yao}"
            f" → {title}"
            f" → {yao_description(yao)}"
            f"{moving}"
        )

    print()


    # --------------------------------------------------------
    # 本卦
    # --------------------------------------------------------

    print("==============================================")
    print("                   本卦")
    print("==============================================")
    print()

    print_hexagram(
        original_bits,
        yaos
    )

    print()

    print(
        f"{original['symbol']}  "
        f"第 {original['number']} 卦"
    )

    print(
        f"【{original['full_name']}】"
    )

    print()

    print(
        "上卦："
        f"{original['upper']['name']} "
        f"{original['upper']['symbol']} "
        f"（{original['upper']['nature']}）"
    )

    print(
        "下卦："
        f"{original['lower']['name']} "
        f"{original['lower']['symbol']} "
        f"（{original['lower']['nature']}）"
    )

    print()


    # --------------------------------------------------------
    # 动爻
    # --------------------------------------------------------

    print("==============================================")
    print("                   动爻")
    print("==============================================")
    print()

    if moving_titles:

        print(
            "动爻："
            + "、".join(
                moving_titles
            )
        )

        print(
            f"动爻数量：{len(moving_titles)}"
        )

    else:

        print("无动爻")

    print()


    # --------------------------------------------------------
    # 变卦
    # --------------------------------------------------------

    print("==============================================")
    print("                   变卦")
    print("==============================================")
    print()

    print_hexagram(
        transformed_bits
    )

    print()

    print(
        f"{transformed['symbol']}  "
        f"第 {transformed['number']} 卦"
    )

    print(
        f"【{transformed['full_name']}】"
    )

    print()

    print(
        "上卦："
        f"{transformed['upper']['name']} "
        f"{transformed['upper']['symbol']} "
        f"（{transformed['upper']['nature']}）"
    )

    print(
        "下卦："
        f"{transformed['lower']['name']} "
        f"{transformed['lower']['symbol']} "
        f"（{transformed['lower']['nature']}）"
    )

    print()


    # --------------------------------------------------------
    # 结果摘要
    # --------------------------------------------------------

    print("==============================================")
    print("                   摘要")
    print("==============================================")
    print()

    print(
        f"本卦：第 {original['number']} 卦 "
        f"{original['full_name']}"
    )

    if moving_titles:

        print(
            "动爻："
            + "、".join(
                moving_titles
            )
        )

    else:

        print(
            "动爻：无"
        )

    print(
        f"变卦：第 {transformed['number']} 卦 "
        f"{transformed['full_name']}"
    )

    print()


    # --------------------------------------------------------
    # 保存历史
    # --------------------------------------------------------

    record = {

        "time": now.isoformat(),

        "question": question,

        "source": (
            "RANDOM.ORG atmospheric noise"
        ),

        "raw_random_numbers": raw,

        "yaos_bottom_to_top": yaos,

        "original_hexagram": {
            "number": original["number"],
            "name": original["full_name"],
        },

        "moving_lines": moving_titles,

        "changed_hexagram": {
            "number": transformed["number"],
            "name": transformed["full_name"],
        },
    }

    save_history(
        record
    )

    print(
        "本次起卦记录已保存到："
    )

    print(
        HISTORY_FILE
    )

    print()
    print(
        "说明：程序不会在 RANDOM.ORG 失败时"
        "偷偷改用本地伪随机数。"
    )

    print()


# ============================================================
# 11. 主入口
# ============================================================

if __name__ == "__main__":

    try:

        cast()

    except KeyboardInterrupt:

        print()
        print()
        print("已取消起卦。")
        print()

    except RuntimeError as e:

        print()
        print("==============================================")
        print("                 起卦失败")
        print("==============================================")
        print()

        print(e)

        print()
        print(
            "没有使用任何伪随机数作为替代。"
        )

        print()
