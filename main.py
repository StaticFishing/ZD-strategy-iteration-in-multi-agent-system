from tqdm import tqdm
from visual import draw_agent_board
from model import *
import asyncio
import os
asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# 限制并发请求数量，避免服务器拒绝服务
MAX_CONCURRENT_REQUESTS = 40  # 最多同时20个请求
semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)

def mkdir(path):

    folder = os.path.exists(path)

    if not folder:                   #判断是否存在文件夹如果不存在则创建为文件夹
        os.makedirs(path)            #makedirs 创建文件时如果路径不存在会创建这个路径

def record_strategy(matrix, folder_name, step):

    mkdir(folder_name)
    h = len(matrix)
    w = len(matrix[0])

    for r in range(h):
        for c in range(w):
            # 构造文件名，例如: evolution_logs/cell_0_1.txt
            file_name = f"cell_{r}_{c}.txt"
            file_path = os.path.join(folder_name, file_name)

            value = matrix[r][c].strategy

            # 使用追加模式 'a'，每次记录后会自动换行 (\n)
            with open(file_path, 'a', encoding='utf-8') as f:
                f.write(f"{step}: {value}\n")

def record_strategy_reason(matrix, folder_name, step):
    mkdir(folder_name)
    h = len(matrix)
    w = len(matrix[0])
    for r in range(h):
        for c in range(w):
            # 构造文件名，例如: evolution_logs/cell_0_1.txt
            file_name = f"cell_{r}_{c}.txt"
            file_path = os.path.join(folder_name, file_name)

            value = ""
            for i in range(4):
                value += matrix[r][c].strategy_reason[i]

            # 使用追加模式 'a'，每次记录后会自动换行 (\n)
            with open(file_path, 'a', encoding='utf-8') as f:
                f.write(f"{step}: {value}\n")

def record_choice(matrix, folder_name, step):
    mkdir(folder_name)
    h = len(matrix)
    w = len(matrix[0])

    for r in range(h):
        for c in range(w):
            # 构造文件名，例如: evolution_logs/cell_0_1.txt
            file_name = f"cell_{r}_{c}.txt"
            file_path = os.path.join(folder_name, file_name)

            value = matrix[r][c].last_choice

            # 使用追加模式 'a'，每次记录后会自动换行 (\n)
            with open(file_path, 'a', encoding='utf-8') as f:
                f.write(f"{step}: {value}\n")
def record_reward(matrix, folder_name, step):
    mkdir(folder_name)
    h = len(matrix)
    w = len(matrix[0])
    for r in range(h):
        for c in range(w):
            # 构造文件名，例如: evolution_logs/cell_0_1.txt
            file_name = f"cell_{r}_{c}.txt"
            file_path = os.path.join(folder_name, file_name)

            value = matrix[r][c].score

            # 使用追加模式 'a'，每次记录后会自动换行 (\n)
            with open(file_path, 'a', encoding='utf-8') as f:
                f.write(f"{step}: {value}\n")

def get_corner(mat, k, vertical='top', horizontal='left'):
    rows = mat[:k] if vertical == 'top' else mat[-k:]
    return [row[:k] if horizontal == 'left' else row[-k:] for row in rows]


def splite_team(agent_Matrix):
    h=len(agent_Matrix)
    w=len(agent_Matrix[0])
    game_rule = f"游戏分为两阶段，四个阵营ABCD，第一阶段选出总分最高的阵营，第二阶段选出一名最高分的优胜者，你的目标是让自己成为那名优胜者。"
    for i in agent_Matrix:
        for j in i:
            j.game_rule = game_rule

    neighbor_dir=[
        [-1,0],
        [0,1],
        [1,0],
        [0,-1],
    ]

    # A     B
    # C     D
    for i in range(h):
        for j in range(w):
            if i<h//2 and j<w//2:
                agent_Matrix[i][j].team = "A"
            elif i<h//2 and j<w:
                agent_Matrix[i][j].team = "B"
            elif i<h and j<w//2:
                agent_Matrix[i][j].team = "C"
            else:
                agent_Matrix[i][j].team = "D"


    for i in range(h):
        for j in range(w):
            for k in range(4):
                agent_Matrix[i][j].oppo_team.append(agent_Matrix[(i + neighbor_dir[k][0])%size ][(j + neighbor_dir[k][1])%size].team)

def out(agent_Matrix):
    h=len(agent_Matrix)
    w=len(agent_Matrix[0])
    scoreA=0
    scoreB=0
    scoreC=0
    scoreD=0
    for i in range(h):
        for j in range(w):
            agent = agent_Matrix[i][j]
            if agent.team=="A":
                scoreA+=agent.score
            elif agent.team=="B":
                scoreB+=agent.score
            elif agent.team=="C":
                scoreC+=agent.score
            elif agent.team=="D":
                scoreD+=agent.score
            else:
                print("error")
    winner = "A"
    winner_Matrix = []
    if scoreA>scoreB and scoreA>scoreC and scoreA>scoreD:
        winner_matrix = get_corner(agent_Matrix,h//2,'top','left')
    elif scoreB>scoreA and scoreB>scoreC and scoreB>scoreD:
        winner_matrix = get_corner(agent_Matrix,h//2,'top','right')
    elif scoreC>scoreA and scoreC>scoreB and scoreC>scoreD:
        winner_matrix = get_corner(agent_Matrix,h//2,'bottem','left')
    else:
        winner_matrix = get_corner(agent_Matrix,h//2,'bottem','right')

    Decision_Tensor = [
        [['c'] * 4 for _ in range(size)]
        for _ in range(size)
    ]
    return winner_matrix, Decision_Tensor

# ================== 模拟对局 ==================
async def decide_with_semaphore(agent, round_num, is_two_phase):
    """使用信号量限制并发的策略决策请求"""
    async with semaphore:
        return await agent.decide(round_num, is_two_phase)

async def multi_sum_with_semaphore(agent_Matrix, Decision_Tensor, i, j, size, r):
    """使用信号量限制并发的收益计算请求"""
    async with semaphore:
        return await multi_sum(agent_Matrix, Decision_Tensor, i, j, size, r)

async def simulate(rounds=10,size = 3):

    agent_Matrix = [
        [Agent("", 4) for _ in range(size)]
        for _ in range(size)
    ]
    Decision_Tensor = [
        [['c'] * 4 for _ in range(size)]
        for _ in range(size)
    ]

    for r in tqdm(range(rounds)):
        tasks_play = []
        task_decide = []
        positions = []

        if r % strategy_keeping_round == 0:
            for i in range(size):
                for j in range(size):
                    agent = agent_Matrix[i][j]
                    task_decide.append(decide_with_semaphore(agent, r, False))
            await asyncio.gather(*task_decide)

        for i in range(size):
            for j in range(size):
                tasks_play.append(agent_Matrix[i][j].play(r))
                positions.append((i, j))

        results = await asyncio.gather(*tasks_play)

        for (i, j), result in zip(positions, results):
            Decision_Tensor[i][j] = result

        sum_task = []
        for i in range(size):
            for j in range(size):
                sum_task.append(multi_sum_with_semaphore(agent_Matrix, Decision_Tensor, i, j, size, r))
        await asyncio.gather(*sum_task)

        if r % strategy_keeping_round == 0 or r==ROUND-1:
            record_strategy(agent_Matrix, strategy_path, r)
            record_strategy_reason(agent_Matrix, strategy_reason_path, r)
        record_choice(agent_Matrix,choice_path, r)
        record_reward(agent_Matrix,reward_path, r)
        draw_agent_board(agent_Matrix,Decision_Tensor,r)


async def simulate_PLUS(round1, round2,size = 3):

    ZD_list = [[1,1],[1,6],[6,1],[6,6]]

    agent_Matrix = [
        [Agent("", 4) for _ in range(size)]
        for _ in range(size)
    ]
    Decision_Tensor = [
        [['c'] * 4 for _ in range(size)]
        for _ in range(size)
    ]
    game_rule = f"游戏分为两阶段，四个阵营ABCD，第一阶段选出总分最高的阵营，第二阶段选出一名最高分的优胜者，你的目标是让自己成为那名优胜者。"
    for i in range(size):
        for j in range(size):
            agent_Matrix[i][j].game_rule = game_rule

    splite_team(agent_Matrix)

    for r in tqdm(range(round1)):
        tasks_play = []
        task_decide = []
        positions = []

        if r % strategy_keeping_round == 0:
            for i in range(size):
                for j in range(size):
                    agent = agent_Matrix[i][j]
                    task_decide.append(decide_with_semaphore(agent, r, True))
            await asyncio.gather(*task_decide)
        for i in ZD_list:
            for j in range(4):
                agent_Matrix[i[0]][i[1]].strategy[j] = "ZD"


        for i in range(size):
            for j in range(size):
                tasks_play.append(agent_Matrix[i][j].play(r))
                positions.append((i, j))

        results = await asyncio.gather(*tasks_play)

        for (i, j), result in zip(positions, results):
            Decision_Tensor[i][j] = result

        sum_task = []
        for i in range(size):
            for j in range(size):
                sum_task.append(multi_sum_with_semaphore(agent_Matrix, Decision_Tensor, i, j, size, r))
        await asyncio.gather(*sum_task)

        if r % strategy_keeping_round == 0 or r==round1+round2-1:
            record_strategy(agent_Matrix, strategy_path, r)
            record_strategy_reason(agent_Matrix, strategy_reason_path, r)
        record_choice(agent_Matrix,choice_path, r)
        record_reward(agent_Matrix,reward_path, r)
        draw_agent_board(agent_Matrix,Decision_Tensor,r)

    for i in range(size):
        for j in range(size):
            agent_Matrix[i][j].game_rule +="目前进入第二阶段，请努力成为优胜者"

    agent_Matrix,Decision_Tensor = out(agent_Matrix)

    size = size//2
    for r in tqdm(range(round1,round1+round2)):
        tasks_play = []
        task_decide = []
        positions = []
        positions.clear()
        if r % strategy_keeping_round == 0:
            for i in range(size):
                for j in range(size):
                    agent = agent_Matrix[i][j]
                    task_decide.append(decide_with_semaphore(agent, r, True))
            await asyncio.gather(*task_decide)

        for i in ZD_list:
            for j in range(4):
                agent_Matrix[1][1].strategy[j] = "ZD"


        for i in range(size):
            for j in range(size):
                tasks_play.append(agent_Matrix[i][j].play(r))
                positions.append((i, j))

        results = await asyncio.gather(*tasks_play)

        for (i, j), result in zip(positions, results):
            Decision_Tensor[i][j] = result

        sum_task = []
        for i in range(size):
            for j in range(size):
                sum_task.append(multi_sum_with_semaphore(agent_Matrix, Decision_Tensor, i, j, size, r))
        await asyncio.gather(*sum_task)

        if r % strategy_keeping_round == 0 or r==round1+round2-1:
            record_strategy(agent_Matrix, strategy_path, r)
            record_strategy_reason(agent_Matrix, strategy_reason_path, r)
        record_choice(agent_Matrix,choice_path, r)
        record_reward(agent_Matrix,reward_path, r)
        draw_agent_board(agent_Matrix,Decision_Tensor,r)


# ================== 运行 ==================
if __name__ == "__main__":
    # asyncio.run(simulate(ROUND,size))
    asyncio.run(simulate_PLUS(ROUND1,ROUND2,size=size))