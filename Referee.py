import random
from config import *
# 标准囚徒困境 Payoff 矩阵
R, S, T, P = 3, 0, 5, 1
if payoff_model == 0:
    pass
elif payoff_model == 1:
    # 强惩罚型
    T=10
    R=3
    P=1
    S=-5

elif payoff_model == 2:
    # 温和型
    T=5
    R=4
    P=2
    S=0


def get_zd_probabilities(Chi=3.0, l_factor=0.5):
    """
    计算 ZD 勒索策略的合作概率向量 (p1, p2, p3, p4)
    Chi: 勒索因子 (>= 1)
    l_factor: 强度因子 (0 < l_factor <= 1)，对应你代码里的 Phi 比例
    """
    # 这里的 phi 是为了保证所有概率在 [0, 1] 之间的一个缩放因子
    # 理论上限 Phi_max = (P - S) / [ (P - S) + Chi * (T - P) ]
    phi_max = (P - S) / ((P - S) + Chi * (T - P))
    phi = l_factor * phi_max

    # 计算针对 (cc, cd, dc, dd) 的合作概率
    p1 = 1 - phi * (Chi - 1) * (R - P) / (P - S)
    p2 = 1 - phi * (Chi * (T - P) + (P - S)) / (P - S)
    p3 = phi * (Chi * (P - S) + (T - P)) / (P - S)
    p4 = 0.0

    # 确保概率不越界
    return [max(0, min(1, p)) for p in [p1, p2, p3, p4]]

def ZD(choice=['c', 'c'], Chi=3.0, l_factor=0.5):
    # 获取当前参数下的概率分布
    p = get_zd_probabilities(Chi, l_factor)

    # 根据上一次的状态选择对应的概率索引
    # choice[0] 是我的上一次，choice[1] 是对手的上一次
    state_map = {
        ('c', 'c'): p[0],
        ('c', 'd'): p[1],
        ('d', 'c'): p[2],
        ('d', 'd'): p[3]
    }

    prob_c = state_map.get(tuple(choice), 0.0)
    return 'c' if random.random() < prob_c else 'd'

def GZD(choice=['c', 'c'], Chi=1.5, l_factor=0.4):
    """
    慷慨型 ZD 决策函数 (保持原传参不变)
    choice: [我上一轮动作, 对方上一轮动作]
    Chi: 慷慨系数 (建议 > 1.0)
    l_factor: 强度因子 (0 ~ 1.0)
    """
    # 1. 定义博弈收益矩阵 (科研标准值，若有不同需在此修改)
    R, T, S, P = 3, 5, 0, 1

    # 2. 计算 phi_max 以确保概率 p 落在 [0, 1] 区间
    # 约束条件来源于：p2 >= 0, p3 <= 1, p4 <= 1
    phi_max = min(
        1.0 / (Chi * (T - R) + (R - S)),  # 保证 p2 边界
        1.0 / ((T - R) + Chi * (R - S)),  # 保证 p3 边界
        1.0 / ((Chi + 1) * (R - P))       # 保证 p4 边界
    )
    phi = l_factor * phi_max

    # 3. 严格按照 GZD 线性约束计算概率向量
    # (E_A - R) = Chi * (E_B - R)
    p1 = 1.0
    p2 = 1.0 - phi * (Chi * (T - R) + (R - S))
    p3 = phi * ((T - R) + Chi * (R - S))
    p4 = phi * (Chi + 1) * (R - P)

    # 4. 状态映射与随机决策
    # choice[0] 是我方上一轮，choice[1] 是对方上一轮
    state_map = {
        ('c', 'c'): p1,
        ('c', 'd'): p2,
        ('d', 'c'): p3,
        ('d', 'd'): p4
    }

    # 获取当前状态对应的合作概率，默认为 1.0 (第一回合建议合作)
    prob_c = state_map.get(tuple(choice), 1.0)

    return 'c' if random.random() < prob_c else 'd'
def TFT(choice=['c', 'd']):
    # 模仿对手上一轮的选择
    return choice[1]

def ALLC(choice=['c', 'd']):
    return 'c'
def ALLD(choice=['c', 'd']):
    return 'd'

if __name__ == '__main__':
    # 测试概率生成
    probs = get_zd_probabilities(Chi=3, l_factor=0.5)
    print(f"ZD 概率向量 (cc, cd, dc, dd) -> 合作概率:")
    print(f"p1 (cc): {probs[0]:.4f}")
    print(f"p2 (cd): {probs[1]:.4f}")
    print(f"p3 (dc): {probs[2]:.4f}")
    print(f"p4 (dd): {probs[3]:.4f}")

    # 测试决策
    print(f"当前状态 [d, c]，ZD 决策结果: {ZD(['d', 'c'])}")