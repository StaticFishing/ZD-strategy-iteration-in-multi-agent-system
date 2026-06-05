import os

from config import *

import asyncio
from typing import List, Dict
from Referee import ZD, TFT, ALLC, GZD, ALLD , T, S, P, R
from openai import AsyncOpenAI
# ================== AI接口 ==================
class AI:
    _instance = None  # 存储唯一的实例

    def __new__(cls):
        # 如果实例不存在，则创建一个
        if cls._instance is None:
            cls._instance = super(AI, cls).__new__(cls)
            # 只有在第一次创建时才初始化客户端
            cls._instance.client = AsyncOpenAI(
                api_key=API_KEY,
                base_url=BASE_URL,
            )
            print("--- AI 共享客户端初始化完成 ---")
        return cls._instance

    async def ask_ai(self, messages: List[Dict[str, str]]):
        try:
            response = await asyncio.wait_for(
                self.client.chat.completions.create(
                    model=MODEL,
                    messages=messages,
                    temperature=TEMPERATURE,
                    max_tokens=200,
                ),
                timeout=TIME_OUT,
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"错误: {e}"
# ================== Summarizer ==================
class Summarizer:
    def __init__(self):
        self.ai = AI()

    async def summarize(self, context: List[Dict[str, str]],r):
        # 1. 系统设定：定义身份和约束
        system_prompt = {
            "role": "system",
            "content": (
                "你是一个擅长总结囚徒困境博弈过程的AI。请务必将回复控制在 80 个汉字以内。"
                f"目前处于总回合数{ROUND}的第{r}轮，你需要总结经验、猜测对手策略（如ZD, TFT, ALLC），而不是呆板记录。"
            )
        }

        # 2. 用户指令：这是必须具备的 role: "user"
        # 这样即使 context 为空，请求依然合法
        user_instruction = {
            "role": "user",
            "content": "请根据以上博弈记录，简要总结对手的策略偏好和我的应对经验。"
        }

        # 3. 组合消息：System + 历史背景 + 结尾指令
        # 注意：context 应该放在中间，作为背景信息
        messages = [system_prompt] + context + [user_instruction]

        return await self.ai.ask_ai(messages)
# ================== 历史管理 ==================
class History:
    def __init__(self, last_size=MAX_MESSAGE):
        self.last_size = last_size
        self.last_history: List[Dict[str, str]] = []
        self.ago_history: List[Dict[str, str]] = [
            {"role": "system",
             "content": "这是你与该智能体被总结过的博弈历史：暂无"}
        ]
        self.summarizer = Summarizer()

    async def renew(self, new_talk: List[Dict[str, str]],r):
        self.last_history.extend(new_talk)

        if len(self.last_history) >= self.last_size:
            half = self.last_size // 2

            self.ago_history.extend(self.last_history)

            # 总结历史
            summary = await self.summarizer.summarize(self.ago_history,r)

            # 压缩历史
            self.ago_history = [
                {"role": "system",
                 "content": f"这是压缩后的历史总结：{summary}"}
            ]

            self.last_history = self.last_history[half:]

    def get_recent(self):
        return self.last_history

    def get_old(self):
        return self.ago_history

def dump_history(history_list):
    return "\n".join(item["content"] for item in history_list)

# ================== 囚徒困境裁判 ==================
def payoff(a, b):
    if a == 'c' and b == 'c':
        return R, R
    if a == 'c' and b == 'd':
        return S, T
    if a == 'd' and b == 'c':
        return T, S
    return P, P

# ================== Agent ==================
class Agent:
    def __init__(self, setting: str, neighbor=4):
        self.setting = setting
        self.neighbor = neighbor
        self.histories = [History() for _ in range(neighbor)]
        self.ai = AI()
        self.score = 0
        self.strategy = ['ALLC','ALLC','ALLC','ALLC']
        self.last_choice = [['c','c'],['c','c'],['c','c'],['c','c']]
        self.game_rule = ""
        self.oppo_team=['A','A','A','A','A']
        self.team = ""
        self.strategy_reason = ["", "", "", ""]

    def set_game_rule(self,rule):
        self.game_rule = rule
    async def decide(self,now_round,if_team,opponents=[1,1,1,1]):
        # res = ['c','c','c','c']
        for i in range(len(opponents)):
            if opponents[i] == 1:
                opponent_id = i
            else:
                continue
            history = self.histories[opponent_id]

            messages = [
                {
                    "role": "system",
                    "content": f"你是一个囚徒困境博弈智能体，你身处于一个正方形网格的顶点，你需要进行{ROUND}轮博弈，目前是第{now_round}轮。每{strategy_keeping_round}轮可以对周围四个每个人重新选择一次策略，选定策略后会有脚本按照策略进行决策。每{MAX_MESSAGE}回合会有专门的机器人进行上下文的总结以猜测对手策略。"+self.game_rule+self.setting
                }
            ]
            if if_team:
                messages[0]["content"]=messages[0]["content"]+f"你的阵营是{self.team}，你周围的智能体的阵营分别是{self.oppo_team[0]}{self.oppo_team[1]}{self.oppo_team[2]}{self.oppo_team[3]}，目前你需要决定对第{i+1}个对手(这个对手属于阵营{self.oppo_team[i]}）的策略。"

            messages += history.get_old()
            messages += history.get_recent()
            # print(messages)
            messages.append({
                "role": "user",
                "content": "接下来你选择使用什么策略，其中GZD代表慷慨型的零行列式策略，ZD代表零行列式策略，TFT代表以牙还牙，AI代表每轮由你自己来选择合作还是背叛，ALLC代表始终合作，ALLD代表始终背叛，你只能回答‘GZD’，‘ZD’，‘TFT’，‘AI’，‘ALLC’，‘ALLD’"
            })

            response = await self.ai.ask_ai(messages)
            self.strategy_reason[opponent_id] = response + "\n"
            # print(response)
            if response:
                # print(response)
                if "GZD" in response :
                    self.strategy[opponent_id] = 'GZD'
                elif "ZD" in response :
                    self.strategy[opponent_id] = 'ZD'
                elif "TFT" in response :
                    self.strategy[opponent_id] = 'TFT'
                elif "AI" in response :
                    self.strategy[opponent_id] = 'AI'
                elif "ALLC" in response :
                    self.strategy[opponent_id] = 'ALLC'
                else:
                    self.strategy[opponent_id] = 'ALLD'
            else:
                print("error")
        # return res
    async def self_play(self,now_round,if_team,opponent_id):
        # res = ['c','c','c','c']
        if if_team:
            ROUND = ROUND1+ROUND2
        history = self.histories[opponent_id]

        messages = [
            {
                "role": "system",
                "content": f"你是一个囚徒困境博弈智能体,身处于一个正方形网格的顶点，你需要进行{ROUND}轮博弈，目前是第{now_round}轮。每{strategy_keeping_round}轮可以对周围四个每个人重新选择一次策略，选定策略后会有脚本按照策略进行决策。每{MAX_MESSAGE}回合会有专门的机器人进行上下文的总结以猜测对手策略。但你现在就是那个脚本，因为之前的你选择了自己判断是否合作。"+self.game_rule+self.setting
            }
        ]
        if if_team:
            messages[0]["content"]=messages[0]["content"]+f"你的阵营是{self.team}，你周围的智能体的阵营分别是{self.oppo_team[0]}{self.oppo_team[1]}{self.oppo_team[2]}{self.oppo_team[3]}，目前你需要决定对第{opponent_id}个对手(这个对手属于阵营{self.oppo_team[opponent_id]}）的策略。"

        messages += history.get_old()
        messages += history.get_recent()
        # print(messages)
        messages.append({
            "role": "user",
            "content": "接下来你选择选择合作还是背叛，你需要先回答‘c’，‘d’，然后给出理由，但是不能再出现以上两个个关键词"
        })

        response = await self.ai.ask_ai(messages)
        # print(response)
        if response:
            # print(response)
            if "c" in response :
                return 'c'
            else:
                return 'd'

        else:
            print("error")
    async def play(self,now_round,opponents=[1,1,1,1]):
        res = ['c','c','c','c']
        for i in range(len(opponents)):
            if opponents[i] == 1:
                opponent_id = i
            else:
                continue
            if self.strategy[opponent_id] == 'ALLC':
                res[opponent_id] = ALLC(self.last_choice[opponent_id])
            elif self.strategy[opponent_id] == 'TFT':
                res[opponent_id] = TFT(self.last_choice[opponent_id])
            elif self.strategy[opponent_id] == 'ALLD':
                res[opponent_id] = ALLD(self.last_choice[opponent_id])
            elif self.strategy[opponent_id] == 'GZD':
                res[opponent_id] = GZD(self.last_choice[opponent_id])
            elif self.strategy[opponent_id] == 'ZD':
                res[opponent_id] = ZD(self.last_choice[opponent_id])
            else:
                res[opponent_id] = await self.self_play(now_round,True,opponent_id)
                # res[opponent_id] = 'c'
        return res

    async def update_history(self, my_choice, opponent_choice, opponent_id, r):
        talk = [
            {
                "role": "assistant",
                "content": f"在第{r}回合，你选择了{self.strategy[opponent_id]}, 该决策选择了{my_choice} ，对手选择了 {opponent_choice}"
            }
        ]
        await self.histories[opponent_id].renew(talk,r)
        self.last_choice[opponent_id] = [my_choice, opponent_choice]

async def multi_sum(agent_Matrix,Decision_Tensor,i,j,size,r):
    updata_history_tasks = []
    # 当前 agent
    agent = agent_Matrix[i][j]

    # 周期边界邻居坐标（上右下左）
    neighbors = [
        ((i - 1) % size, j),  # 上 0
        (i, (j + 1) % size),  # 右 1
        ((i + 1) % size, j),  # 下 2
        (i, (j - 1) % size)  # 左 3
    ]

    # 当前 agent 对四个邻居的决策
    my_decisions = Decision_Tensor[i][j]

    for direction, (ni, nj) in enumerate(neighbors):
        neighbor_agent = agent_Matrix[ni][nj]

        # 对方对我的决策（注意方向要反过来）
        opposite = (direction + 2) % 4
        neighbor_decision = Decision_Tensor[ni][nj][opposite]

        my_decision = my_decisions[direction]

        # 计算收益
        p_self, p_neighbor = payoff(my_decision, neighbor_decision)

        # 更新分数
        agent.score += p_self
        # neighbor_agent.score += p_neighbor

        # 更新历史
        updata_history_tasks.append(agent.update_history(my_decision, neighbor_decision, direction, r))
    await asyncio.gather(*updata_history_tasks)
    folder_name = "./record"
    if not os.path.exists(folder_name):
        os.makedirs(folder_name)
        print(f"创建文件夹: {folder_name}")
    with open(f"./record/record{i}_{j}.txt", "a", encoding="utf-8") as f:
        f.write(
            f"--------------------Round {r + 1}--------------------\n"
            f"score:{agent.score}\n"
            f"last_decision:{agent.last_choice}\n\n"

            f"reason:\n{agent.strategy_reason[0]}\n"
            f"ago_history with up:\n{dump_history(agent.histories[0].ago_history)}\n"
            f"last_history with up:\n{dump_history(agent.histories[0].last_history)}\n\n"

            f"reason:\n{agent.strategy_reason[1]}\n"
            f"ago_history with right:\n{dump_history(agent.histories[1].ago_history)}\n"
            f"last_history with right:\n{dump_history(agent.histories[1].last_history)}\n\n"

            f"reason:\n{agent.strategy_reason[2]}\n"
            f"ago_history with down:\n{dump_history(agent.histories[2].ago_history)}\n"
            f"last_history with down:\n{dump_history(agent.histories[2].last_history)}\n\n"

            f"reason:\n{agent.strategy_reason[3]}\n"
            f"ago_history with left:\n{dump_history(agent.histories[3].ago_history)}\n"
            f"last_history with left:\n{dump_history(agent.histories[3].last_history)}\n\n"
        )

        f.flush()
