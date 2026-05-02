from __future__ import annotations

import asyncio
import math
import re
import random
import json
import os
from datetime import datetime
from typing import Optional, Tuple, Dict, Any, List, Set, Callable
from dataclasses import dataclass, field

import aiohttp

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.provider import ProviderRequest
from astrbot.api.star import Context, Star, register
from astrbot.api.all import AstrBotConfig

PLUGIN_NAME = "astrbot_plugin_abds"
PLUGIN_AUTHOR = "Ryan114514"
PLUGIN_VERSION = "7.0.0"
PLUGIN_DESC = "阿拜多斯完整数字生命状态机 + 全维度模拟 + DeepSeek 决策"

# ======================== 常量与地图数据 ========================
COORD_UNIT_KM = 5.0
WALK_SPEED = 5
BIKE_SPEED = 15
CAR_SPEED = 60

MAP_LOCATIONS = [
    ("高中旧址主楼",       -3,   6),
    ("学校正门",           -5,  10),
    ("对策委员会活动室",   -2,   8),
    ("学生会副会长室",     -4,   7),
    ("天文台/储藏室",      -1,   9),
    ("教室2-B",             0,   7),
    ("旧体育馆",           -1,   2),
    ("屋顶水塔",           -4,  11),
    ("废弃便利店",         -7,   5),
    ("凯撒黑银行",         75, -42),
    ("凯撒集团PMC总部",    80, -40),
    ("赃物市场",           65, -45),
    ("柴关拉面分店",       70, -50),
    ("废弃工厂/垃圾场",    62, -35),
    ("35-9区中转车站",     -15, -65),
    ("阿拜多斯中央车站",   -45,  25),
    ("柴关公园长椅",       -1,   2),
    ("旧车棚",             -6,   4),
    ("学生会寝室",         -3,   5),
    ("旧保健室",           -4,   6),
    ("天使24分店",         10,   5),
    ("柴关拉面总店",        5,   8),
    ("贫民窟市集",         15,  25),
    ("干涸绿洲",           45,  50),
    ("大绿洲车站",         40,  48),
    ("头盔团补给站",       -80, -10),
    ("列车炮谢玛塔",       -85,  85),
    ("阿拜多斯度假村",    120, -120),
]

LOCATION_DICT: Dict[str, Tuple[int, int]] = {name: (x, y) for name, x, y in MAP_LOCATIONS}
ALL_LOCATIONS = list(LOCATION_DICT.keys())
UPDATE_PATTERN = re.compile(r'\[ABDS_UPDATE:\s*(.+?)\]', re.DOTALL)

# ======================== 天气系统 ========================
WEATHER_TYPES = {
    "晴朗": {"desc": "烈日当空，沙地反射着刺眼的光", "speed_factor": 1.0, "thirst_bonus": 2, "hygiene_bonus": 1},
    "多云": {"desc": "云层遮住部分阳光，稍显凉爽", "speed_factor": 1.0, "thirst_bonus": 0, "hygiene_bonus": 0},
    "沙尘暴": {"desc": "狂风裹挟黄沙，能见度极低", "speed_factor": 0.6, "thirst_bonus": 4, "hygiene_bonus": 5},
    "热浪": {"desc": "空气扭曲，热得让人喘不过气", "speed_factor": 0.8, "thirst_bonus": 6, "hygiene_bonus": 2},
    "夜晚": {"desc": "星空璀璨，沙漠寂静寒冷", "speed_factor": 0.9, "thirst_bonus": -1, "hygiene_bonus": 0}
}

class WeatherSystem:
    def __init__(self):
        self.current_weather = "晴朗"
        self.step_counter = 0.0
    def update(self, real_hours: float):
        self.step_counter += real_hours
        if self.step_counter >= 1.0:
            self.step_counter = 0
            if random.random() < 0.2:
                self.current_weather = random.choice(list(WEATHER_TYPES.keys()))
    def get_speed_factor(self) -> float:
        return WEATHER_TYPES[self.current_weather]["speed_factor"]
    def get_description(self) -> str:
        return WEATHER_TYPES[self.current_weather]["desc"]
    def get_thirst_bonus(self) -> int:
        return WEATHER_TYPES[self.current_weather]["thirst_bonus"]
    def get_hygiene_bonus(self) -> int:
        return WEATHER_TYPES[self.current_weather]["hygiene_bonus"]

# ======================== NPC 系统 ========================
NPC_LIST = [
    {"name": "砂狼白子", "personality": "沉默寡言，热爱骑行", "avatar": "🐺", "friend_effect": 10, "lonely_effect": -20},
    {"name": "奥空绫音", "personality": "认真负责，情报分析", "avatar": "📡", "friend_effect": 8, "lonely_effect": -15},
    {"name": "黑见芹香", "personality": "毒舌但善良", "avatar": "💼", "friend_effect": 5, "lonely_effect": -10},
    {"name": "十六夜野宫", "personality": "温柔大小姐", "avatar": "🍵", "friend_effect": 12, "lonely_effect": -25},
    {"name": "柴关大将", "personality": "豪迈拉面师傅", "avatar": "🍜", "friend_effect": 15, "lonely_effect": -10},
    {"name": "头盔团小弟", "personality": "胆小", "avatar": "🪖", "friend_effect": -5, "lonely_effect": 5},
    {"name": "凯撒PMC士兵", "personality": "冷酷", "avatar": "🔫", "friend_effect": -15, "lonely_effect": 10},
    {"name": "绿洲商人", "personality": "精明", "avatar": "💎", "friend_effect": 5, "lonely_effect": -5},
    {"name": "流浪学者", "personality": "考古学家", "avatar": "📚", "friend_effect": 8, "lonely_effect": -8},
    {"name": "旧校舍幽灵", "personality": "神秘", "avatar": "👻", "friend_effect": 0, "lonely_effect": -30},
]

class NPCManager:
    def __init__(self, locations_dict: Dict[str, Tuple[int, int]]):
        self.npcs = []
        loc_coords = list(locations_dict.values())
        for npc_info in NPC_LIST:
            x, y = random.choice(loc_coords)
            x += random.uniform(-0.5, 0.5)
            y += random.uniform(-0.5, 0.5)
            self.npcs.append({
                "name": npc_info["name"],
                "personality": npc_info["personality"],
                "avatar": npc_info["avatar"],
                "friend_effect": npc_info["friend_effect"],
                "lonely_effect": npc_info["lonely_effect"],
                "x": x, "y": y
            })
    def tick(self, real_hours: float):
        for npc in self.npcs:
            max_delta = 0.5 * real_hours
            dx = random.uniform(-max_delta, max_delta)
            dy = random.uniform(-max_delta, max_delta)
            npc["x"] += dx
            npc["y"] += dy
            npc["x"] = max(-100, min(100, npc["x"]))
            npc["y"] = max(-100, min(100, npc["y"]))
    def get_nearby_npcs(self, star_x: float, star_y: float, radius_km: float = 15.0) -> List[Dict]:
        nearby = []
        for npc in self.npcs:
            dx = (npc["x"] - star_x) * COORD_UNIT_KM
            dy = (npc["y"] - star_y) * COORD_UNIT_KM
            dist = math.hypot(dx, dy)
            if dist <= radius_km:
                nearby.append({**npc, "distance_km": round(dist, 1)})
        return nearby

# ======================== DeepSeek 帮助类 ========================
class DeepSeekHelper:
    def __init__(self, api_key: str, base_url: str, model: str):
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.enabled = bool(api_key)
    async def generate(self, prompt: str, system_prompt: str = "") -> Optional[str]:
        if not self.enabled:
            return None
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt or "你是一个阿拜多斯世界的叙事助手。"},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.7,
            "max_tokens": 300
        }
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(f"{self.base_url}/chat/completions", json=payload, headers=headers, timeout=10) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        return data["choices"][0]["message"]["content"]
        except Exception as e:
            logger.error(f"DeepSeek 失败: {e}")
        return None

# ======================== 全维度状态定义 ========================
@dataclass
class AbydosState:
    # ---- 核心生理 ----
    stamina: float = 80.0          # 体能 0-100
    health: float = 85.0           # 健康 0-100
    perception_clarity: float = 0.9  # 感知清晰度 0-1
    thirst_drive: float = 0.4      # 口渴驱动力 0-1
    hunger_drive: float = 0.3      # 饥饿驱动力 0-1
    sleep_drive: float = 0.2       # 睡眠驱动力 0-1
    safety_drive: float = 0.5      # 安全驱动力 0-1

    # ---- 情绪系统 ----
    valence: float = 0.2            # 效价 -1..1
    arousal: float = 0.4           # 唤醒度 0-1
    emotional_stability: float = 0.7 # 情绪稳定度 0-1
    stress: float = 30.0           # 压力 0-100
    emotional_memory_weight: float = 0.5  # 情感记忆权重 0-1

    # ---- 认知系统 ----
    cognitive_pool: float = 70.0    # 认知资源池 0-100
    attention_focus: float = 0.6    # 注意力聚焦度 0-1
    memory_activation: float = 0.7  # 记忆激活度(平均检索成功率) 0-1
    learning_efficiency: float = 0.5 # 学习效率系数 0-1

    # ---- 人格 (大五) ----
    openness: float = 0.2           # 开放性 -1..1
    conscientiousness: float = 0.5  # 尽责性 -1..1
    extraversion: float = 0.1       # 外向性 -1..1
    agreeableness: float = 0.6      # 宜人性 -1..1
    neuroticism: float = 0.4        # 神经质 -1..1

    # ---- 价值观权重 (和为1) ----
    values: Dict[str, float] = field(default_factory=lambda: {
        "security": 0.3, "autonomy": 0.2, "achievement": 0.2, "care": 0.2, "fairness": 0.1
    })

    # ---- 社交关系 (以用户uid为key，这里简化只存一个对“用户”的关系) ----
    relationship_intimacy: float = 0.3   # -1..1
    social_energy: float = 60.0         # 0-100
    trust: float = 0.6                  # 0-1
    perceived_social_evaluation: float = 0.5  # 0-1

    # ---- 动机与目标 ----
    current_goal_intensity: float = 0.4    # 0-1
    goal_progress: float = 0.2             # 0-100%
    curiosity_drive: float = 0.6           # 0-1

    # ---- 成长与痕迹 ----
    skills: Dict[str, float] = field(default_factory=lambda: {
        "cycling": 30.0, "social": 40.0, "combat": 25.0, "survival": 35.0
    })  # 0-100
    worldview_complexity: float = 30.0      # 0-100 (知识图谱节点数模拟)
    key_events: List[Dict[str, Any]] = field(default_factory=list)  # 关键事件印记

    # ---- 兼容旧十维 (方便原有逻辑) ----
    hunger: float = 30.0
    thirst: float = 40.0
    energy: float = 70.0
    sleepiness: float = 20.0
    boredom: float = 20.0
    loneliness: float = 50.0
    hygiene: float = 30.0
    safety: float = 80.0
    friendliness: float = 60.0
    curiosity: float = 40.0

    def to_dict(self) -> Dict[str, float]:
        """导出所有标量属性（用于保存/恢复）"""
        d = {}
        for k, v in self.__dict__.items():
            if k in ("values", "skills", "key_events"):
                continue
            if isinstance(v, (int, float)):
                d[k] = v
        d["values"] = self.values.copy()
        d["skills"] = self.skills.copy()
        d["key_events"] = self.key_events.copy()
        return d

    def from_dict(self, data: Dict):
        for k, v in data.items():
            if k in ("values", "skills", "key_events"):
                continue
            if hasattr(self, k):
                setattr(self, k, v)
        if "values" in data:
            self.values.update(data["values"])
        if "skills" in data:
            self.skills.update(data["skills"])
        if "key_events" in data:
            self.key_events = data["key_events"]

    def clamp_all(self):
        """将所有数值限制在合理范围"""
        for name, field_val in self.__dataclass_fields__.items():
            if name in ("values", "skills", "key_events"):
                continue
            val = getattr(self, name)
            if isinstance(val, float) or isinstance(val, int):
                if name in ("valence", "perception_clarity", "arousal", "emotional_stability",
                            "memory_activation", "learning_efficiency", "trust",
                            "perceived_social_evaluation", "current_goal_intensity",
                            "curiosity_drive", "emotional_memory_weight", "attention_focus",
                            "openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism"):
                    setattr(self, name, max(-1.0 if "valence" in name else 0.0, min(1.0, val)))
                else:
                    setattr(self, name, max(0.0, min(100.0, val)))
        # 十维兼容属性
        for attr in ["hunger","thirst","energy","sleepiness","boredom","loneliness","hygiene","safety","friendliness","curiosity"]:
            val = getattr(self, attr)
            setattr(self, attr, max(0, min(100, val)))
        # 价值观归一化
        total = sum(self.values.values())
        if total > 0:
            for k in self.values:
                self.values[k] /= total

# ======================== 因果矩阵（新旧维度混合） ========================
CAUSAL_MATRIX = {
    # 生理 -> 其他
    "hunger": {"energy": -3, "friendliness": -1, "safety": -1, "boredom": +2, "stress": +2, "health": -0.5},
    "thirst": {"energy": -4, "sleepiness": +2, "hygiene": -1, "stress": +3, "health": -0.8},
    "energy": {"sleepiness": -2, "boredom": -3, "curiosity": +1, "stamina": -5, "cognitive_pool": -4, "arousal": -0.1},
    "sleepiness": {"energy": -3, "boredom": +2, "safety": -1, "perception_clarity": -0.2, "cognitive_pool": -5},
    "boredom": {"curiosity": -2, "friendliness": -1, "loneliness": +2, "curiosity_drive": +0.1, "valence": -0.05},
    "loneliness": {"friendliness": -2, "curiosity": -1, "safety": -1, "social_energy": -3, "valence": -0.1},
    "hygiene": {"safety": +1, "friendliness": +1, "health": +0.5, "perceived_social_evaluation": +0.05},
    "safety": {"sleepiness": -1, "hygiene": -1, "friendliness": +1, "stress": -5, "safety_drive": -0.1},
    "friendliness": {"loneliness": -3, "safety": +1, "boredom": -1, "relationship_intimacy": +0.02, "social_energy": +2},
    "curiosity": {"boredom": -2, "loneliness": -1, "energy": -1, "curiosity_drive": -0.1, "learning_efficiency": +0.05},
    
    # 新增维度间的因果
    "stress": {"health": -2, "cognitive_pool": -3, "emotional_stability": -0.05, "valence": -0.1, "arousal": +0.1},
    "health": {"stamina": -0.5, "perception_clarity": -0.1, "stress": -2},
    "stamina": {"energy": -2, "sleepiness": +2, "cognitive_pool": -1},
    "valence": {"friendliness": +1, "curiosity": +1, "arousal": 0.0},
    "arousal": {"attention_focus": +0.1, "cognitive_pool": -1},
    "cognitive_pool": {"learning_efficiency": -0.1, "attention_focus": +0.05},
    "social_energy": {"relationship_intimacy": -0.01, "friendliness": +1},
    "curiosity_drive": {"curiosity": +3, "boredom": -2},
}

# ======================== 状态 API 控制器（可选） ========================
class StateAPIController:
    def __init__(self, api_url: str, api_key: str, model: str):
        self.api_url = api_url
        self.api_key = api_key
        self.model = model
        self.enabled = bool(api_url)
    async def get_state_adjustments(self, current_stats: Dict[str, float], context: Dict[str, Any]) -> Optional[Dict[str, float]]:
        if not self.enabled:
            return None
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        prompt = f"""
你是一个深度状态机调控器。当前角色星野的所有维度值如下（数值含义见括号）：
{json.dumps(current_stats, indent=2)}
上下文：
- 移动中: {context.get('is_moving', False)}
- 天气: {context.get('weather', '未知')}
- 附近NPC数: {context.get('nearby_npcs', 0)}
- 地点: {context.get('location', '未知')}
- 时间步长(小时): {context.get('real_hours', 0.00833)}

请根据数字生命的内在逻辑和外部刺激，返回每个维度应该产生的变化量(delta)，范围 -15~+15(连续值)或 -0.3~+0.3(比例类)。输出必须是纯JSON，键名与输入一致。
"""
        payload = {
            "model": self.model or "gpt-3.5-turbo",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.5,
            "max_tokens": 800
        }
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(self.api_url, json=payload, headers=headers, timeout=10) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        content = data["choices"][0]["message"]["content"]
                        json_start = content.find('{')
                        json_end = content.rfind('}') + 1
                        if json_start != -1 and json_end > json_start:
                            delta_dict = json.loads(content[json_start:json_end])
                            return {k: v for k, v in delta_dict.items() if k in current_stats}
        except Exception as e:
            logger.error(f"状态API调用失败: {e}")
        return None

# ======================== 主插件类 ========================
@register(name=PLUGIN_NAME, author=PLUGIN_AUTHOR, desc=PLUGIN_DESC, version=PLUGIN_VERSION)
class AbydosFullSimulationPlugin(Star):
    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        self.enable_sim = config.get("enable_simulation", True)
        self.interval = config.get("sim_interval", 30)  # 秒
        self.backup_file = config.get("state_backup_file", "data/abds_state.json")
        
        # DeepSeek
        self.deepseek = DeepSeekHelper(
            api_key=config.get("deepseek_api_key", ""),
            base_url=config.get("deepseek_base_url", "https://api.deepseek.com/v1"),
            model=config.get("deepseek_model", "deepseek-chat")
        )
        self.enable_weather = config.get("enable_weather", True)
        self.enable_npc = config.get("enable_npc", True)
        self.enable_full_state = config.get("enable_full_state", True)
        
        self.state_api = StateAPIController(
            api_url=config.get("state_api_url", ""),
            api_key=config.get("state_api_key", ""),
            model=config.get("state_api_model", "")
        )
        
        # 地图与移动状态
        self.current_location = "对策委员会活动室"
        self.current_coord = LOCATION_DICT[self.current_location]
        self.destination: Optional[str] = None
        self.dest_coord: Optional[Tuple[int, int]] = None
        self.speed_kmh: float = 0.0
        self.travel_mode: str = ""
        self.visited_locations: Set[str] = {self.current_location}
        
        # 核心状态对象
        self.state = AbydosState()
        self.weather = WeatherSystem() if self.enable_weather else None
        self.npc_manager = NPCManager(LOCATION_DICT) if self.enable_npc else None
        
        # 兼容旧接口：将state中的十维映射到属性（用于原有方法）
        self._sync_state_to_attrs()
        
        self._lock = asyncio.Lock()
        self._bg_task: Optional[asyncio.Task] = None
        self._stop_event = asyncio.Event()
        
        # 尝试加载备份
        self._load_backup()
        
        if self.enable_sim:
            self._bg_task = asyncio.create_task(self._background_update())
            logger.info("[阿拜多斯] 全维度数字生命模拟已启动")
    
    def _sync_state_to_attrs(self):
        """将 state 中的十维同步到 self.hunger 等属性，供旧代码使用"""
        self.hunger = self.state.hunger
        self.thirst = self.state.thirst
        self.energy = self.state.energy
        self.sleepiness = self.state.sleepiness
        self.boredom = self.state.boredom
        self.loneliness = self.state.loneliness
        self.hygiene = self.state.hygiene
        self.safety = self.state.safety
        self.friendliness = self.state.friendliness
        self.curiosity = self.state.curiosity
    
    def _sync_attrs_to_state(self):
        """反向同步（在应用变化后调用）"""
        self.state.hunger = self.hunger
        self.state.thirst = self.thirst
        self.state.energy = self.energy
        self.state.sleepiness = self.sleepiness
        self.state.boredom = self.boredom
        self.state.loneliness = self.loneliness
        self.state.hygiene = self.hygiene
        self.state.safety = self.safety
        self.state.friendliness = self.friendliness
        self.state.curiosity = self.curiosity
        self.state.clamp_all()
    
    def _load_backup(self):
        if os.path.exists(self.backup_file):
            try:
                with open(self.backup_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.state.from_dict(data)
                self._sync_attrs_to_state()
                logger.info("[阿拜多斯] 状态备份已恢复")
            except Exception as e:
                logger.error(f"恢复备份失败: {e}")
    
    def _save_backup(self):
        try:
            os.makedirs(os.path.dirname(self.backup_file), exist_ok=True)
            with open(self.backup_file, "w", encoding="utf-8") as f:
                json.dump(self.state.to_dict(), f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"保存备份失败: {e}")
    
    # ------------------ 辅助函数 ------------------
    @staticmethod
    def _distance_km(c1: Tuple[float, float], c2: Tuple[float, float]) -> float:
        return math.hypot(c1[0]-c2[0], c1[1]-c2[1]) * COORD_UNIT_KM
    
    def _travel_time_hours(self, km: float) -> float:
        return km / self.speed_kmh if self.speed_kmh > 0 else 999.0
    
    @staticmethod
    def _choose_speed_and_mode(dist_km: float) -> Tuple[float, str]:
        if dist_km < 2: return WALK_SPEED, "步行"
        elif dist_km < 40: return BIKE_SPEED, "骑行"
        else: return CAR_SPEED, "乘车"
    
    # ------------------ 核心更新逻辑 ------------------
    async def _update_all_stats(self, real_hours: float, is_moving: bool, nearby_npcs_count: int, is_night: bool):
        """应用所有维度变化，包括因果矩阵和外部因素"""
        # 构建当前维度字典
        current_stats = self.state.to_dict()
        # 过滤掉非数值的keys
        numeric_keys = [k for k, v in current_stats.items() if isinstance(v, (int, float)) and k not in ("values","skills","key_events")]
        current_numeric = {k: current_stats[k] for k in numeric_keys}
        
        # 尝试调用第二API
        ctx = {
            "is_moving": is_moving,
            "weather": self.weather.current_weather if self.weather else "未知",
            "nearby_npcs": nearby_npcs_count,
            "location": self.current_location,
            "real_hours": real_hours
        }
        api_deltas = await self.state_api.get_state_adjustments(current_numeric, ctx)
        
        if api_deltas is not None:
            deltas = api_deltas
        else:
            # 内置增量计算
            deltas = {}
            # 基础生理变化
            thirst_bonus = self.weather.get_thirst_bonus() if self.weather else 0
            hygiene_bonus = self.weather.get_hygiene_bonus() if self.weather else 0
            deltas["hunger"] = (10 if is_moving else 8) * real_hours
            deltas["thirst"] = (6 + thirst_bonus) * real_hours
            deltas["energy"] = (-10 if is_moving else -4) * real_hours
            deltas["sleepiness"] = (3 if is_moving else 5) * real_hours + (3 if is_night else 0) * real_hours
            deltas["boredom"] = (-8 if is_moving else 6) * real_hours
            deltas["loneliness"] = (3 - nearby_npcs_count * 2) * real_hours
            deltas["hygiene"] = (2 + hygiene_bonus) * real_hours
            deltas["safety"] = (-2 if "黑市" in self.current_location or "PMC" in self.current_location else 0) * real_hours
            deltas["friendliness"] = (-1 if is_moving else 0) * real_hours
            deltas["curiosity"] = (-2 if (not is_moving and self.state.boredom > 70) else 1) * real_hours
            
            # 新增维度基础速率
            deltas["stamina"] = (-5 if is_moving else -2) * real_hours
            deltas["health"] = (-1 if self.state.stress > 70 else 0.5) * real_hours
            deltas["perception_clarity"] = (-0.05 if self.state.sleepiness > 70 else 0.01) * real_hours
            deltas["stress"] = (2 if is_moving else 1) * real_hours + (nearby_npcs_count * -0.5) * real_hours
            deltas["valence"] = (0.02 if nearby_npcs_count > 0 else -0.01) * real_hours
            deltas["arousal"] = (0.05 if is_moving else 0.0) * real_hours
            deltas["cognitive_pool"] = (-3 if is_moving else -1) * real_hours
            deltas["social_energy"] = (2 if nearby_npcs_count > 0 and self.state.extraversion > 0 else -1) * real_hours
            deltas["curiosity_drive"] = (0.05 if self.state.boredom > 70 else -0.02) * real_hours
            deltas["relationship_intimacy"] = (0.01 * nearby_npcs_count) * real_hours if nearby_npcs_count > 0 else -0.005 * real_hours
            
            # 随机噪声
            for k in deltas:
                deltas[k] += random.uniform(-1.5, 1.5) * real_hours
            
            # 应用因果矩阵
            # 先获取所有当前值
            all_vals = {}
            for k in set(list(deltas.keys()) + list(CAUSAL_MATRIX.keys())):
                if hasattr(self.state, k):
                    all_vals[k] = getattr(self.state, k)
                elif hasattr(self, k):
                    all_vals[k] = getattr(self, k)
            for src, targets in CAUSAL_MATRIX.items():
                src_val = all_vals.get(src, 50)
                strength = src_val / 100.0
                for tgt, base_coef in targets.items():
                    effect = base_coef * strength * real_hours
                    deltas[tgt] = deltas.get(tgt, 0) + effect
        
        # 应用所有delta
        for k, delta in deltas.items():
            if hasattr(self.state, k):
                old = getattr(self.state, k)
                new = old + delta
                setattr(self.state, k, new)
            elif hasattr(self, k):
                old = getattr(self, k)
                new = old + delta
                setattr(self, k, new)
        
        # 十维同步
        self._sync_attrs_to_state()
        
        # 特殊规则：驱动力基于对应维度
        self.state.thirst_drive = min(1.0, self.state.thirst / 100.0)
        self.state.hunger_drive = min(1.0, self.state.hunger / 100.0)
        self.state.sleep_drive = min(1.0, self.state.sleepiness / 100.0)
        self.state.safety_drive = min(1.0, (100 - self.state.safety) / 100.0)
        
        # 被动技能提升（基于活动）
        if "骑行" in self.travel_mode:
            self.state.skills["cycling"] = min(100, self.state.skills["cycling"] + 0.2 * real_hours)
        if nearby_npcs_count > 0:
            self.state.skills["social"] = min(100, self.state.skills["social"] + 0.1 * real_hours)
        
        # 世界观复杂度缓慢增长
        self.state.worldview_complexity = min(100, self.state.worldview_complexity + 0.01 * real_hours)
        
        # 边界裁剪
        self.state.clamp_all()
        self._sync_attrs_to_state()
    
    def _apply_location_recovery(self, location: str):
        """根据地点触发特殊效果"""
        if "柴关拉面" in location:
            self.state.hunger = 0
            self.state.thirst = max(0, self.state.thirst - 30)
            self.state.friendliness = min(100, self.state.friendliness + 10)
            self.state.valence = min(1.0, self.state.valence + 0.2)
        if "天使24" in location or "便利店" in location:
            self.state.thirst = max(0, self.state.thirst - 50)
            self.state.hunger = max(0, self.state.hunger - 20)
        if "绿洲" in location:
            self.state.thirst = max(0, self.state.thirst - 80)
            self.state.hygiene = max(0, self.state.hygiene - 40)
        if location in ["学生会寝室", "对策委员会活动室"]:
            self.state.energy = 100
            self.state.sleepiness = 0
            self.state.stamina = min(100, self.state.stamina + 20)
        if "保健室" in location:
            self.state.energy = min(100, self.state.energy + 30)
            self.state.sleepiness = max(0, self.state.sleepiness - 20)
            self.state.health = min(100, self.state.health + 10)
        if "PMC" in location or "黑银行" in location:
            self.state.safety = max(0, self.state.safety - 30)
            self.state.stress = min(100, self.state.stress + 15)
        else:
            self.state.safety = min(100, self.state.safety + 10)
        if location not in self.visited_locations:
            self.state.curiosity = min(100, self.state.curiosity + 30)
            self.state.curiosity_drive = min(1.0, self.state.curiosity_drive + 0.3)
            self.state.worldview_complexity = min(100, self.state.worldview_complexity + 2)
            self.visited_locations.add(location)
        else:
            self.state.curiosity = max(0, self.state.curiosity - 5)
        
        self._sync_attrs_to_state()
    
    async def _tick_movement(self, real_hours: float):
        if self.destination is None:
            return
        speed_factor = self.weather.get_speed_factor() if self.weather else 1.0
        effective_speed = self.speed_kmh * speed_factor
        max_km = effective_speed * real_hours
        remaining = self._distance_km(self.current_coord, self.dest_coord)
        if remaining <= max_km or remaining < 0.01:
            # 到达
            self.current_coord = self.dest_coord
            self.current_location = self.destination
            self._apply_location_recovery(self.current_location)
            logger.info(f"[到达] {self.current_location}")
            self.destination = None
            self.dest_coord = None
            self.speed_kmh = 0.0
            self.travel_mode = ""
        else:
            ratio = max_km / remaining
            new_x = self.current_coord[0] + (self.dest_coord[0] - self.current_coord[0]) * ratio
            new_y = self.current_coord[1] + (self.dest_coord[1] - self.current_coord[1]) * ratio
            self.current_coord = (round(new_x,2), round(new_y,2))
    
    async def _get_enhanced_environment(self, real_time_str: str) -> str:
        async with self._lock:
            if self.destination:
                remaining = self._distance_km(self.current_coord, self.dest_coord)
                loc_str = f"前往{self.destination}的路上（剩余{remaining:.0f}km）"
            else:
                loc_str = self.current_location
            weather_desc = self.weather.get_description() if self.weather else "无特殊天气"
            
            nearby_npcs = []
            if self.npc_manager:
                nearby_npcs = self.npc_manager.get_nearby_npcs(self.current_coord[0], self.current_coord[1], 12.0)
            npc_text = "、".join([f"{n['avatar']}{n['name']}({n['distance_km']}km)" for n in nearby_npcs[:3]]) if nearby_npcs else "无"
            
            # 汇总关键状态（精简版60字符）
            stats_short = (
                f"🍽️{self.state.hunger:.0f} 💧{self.state.thirst:.0f} ⚡{self.state.energy:.0f} 😴{self.state.sleepiness:.0f} "
                f"🎲{self.state.boredom:.0f} 💔{self.state.loneliness:.0f} 🛡️{self.state.safety:.0f} 🤝{self.state.friendliness:.0f}"
            )
            # 情绪表达
            if self.state.valence > 0.5:
                mood = "😊 心情愉悦"
            elif self.state.valence < -0.3:
                mood = "😞 情绪低落"
            else:
                mood = "😐 平静"
            base_env = f"[{loc_str}] 🌤️{weather_desc} | 👥附近: {npc_text}\n{stats_short} | {mood} | 压力:{self.state.stress:.0f}"
            
            deepseek_part = ""
            if self.deepseek.enabled:
                prompt = f"星野当前状态：{stats_short}，位置{loc_str}，天气{weather_desc}，压力{self.state.stress:.0f}。请用一句话描写她的感受或环境，不超过30字。"
                resp = await self.deepseek.generate(prompt, "你是星野，慵懒但真实。")
                if resp:
                    deepseek_part = f"\n✨ {resp}"
            return f"{base_env}{deepseek_part}\n🕒 {real_time_str}"
    
    async def _apply_update(self, action: str):
        action = action.strip()
        if action.startswith("移动至"):
            if self.destination:
                return
            target = action[3:].strip()
            if target not in LOCATION_DICT:
                logger.warning(f"未知地点: {target}")
                return
            if target == self.current_location:
                return
            new_coord = LOCATION_DICT[target]
            dist = self._distance_km(self.current_coord, new_coord)
            speed, mode = self._choose_speed_and_mode(dist)
            self.destination = target
            self.dest_coord = new_coord
            self.speed_kmh = speed
            self.travel_mode = mode
            logger.info(f"[出发] {self.current_location} → {target} ({dist:.1f}km, {mode})")
        elif action == "停留":
            logger.debug("[停留] 星野留在原地")
        else:
            logger.debug(f"未知指令: {action}")
    
    # ------------------ 后台主循环 ------------------
    async def _background_update(self):
        while not self._stop_event.is_set():
            await asyncio.sleep(self.interval)
            try:
                real_hours = self.interval / 3600.0
                async with self._lock:
                    if self.weather:
                        self.weather.update(real_hours)
                    if self.npc_manager:
                        self.npc_manager.tick(real_hours)
                    nearby = []
                    if self.npc_manager:
                        nearby = self.npc_manager.get_nearby_npcs(self.current_coord[0], self.current_coord[1], 12.0)
                    nearby_count = len(nearby)
                    is_night = (datetime.now().hour >= 20 or datetime.now().hour <= 5)
                    is_moving = (self.destination is not None)
                    
                    await self._update_all_stats(real_hours, is_moving, nearby_count, is_night)
                    await self._tick_movement(real_hours)
                    
                    real_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    env = await self._get_enhanced_environment(real_time_str)
                    self._save_backup()
                
                provider = self.context.get_using_provider()
                if not provider:
                    logger.warning("[后台] 无可用 Provider，跳过本轮决策")
                    continue
                
                # LLM决策（带重试）
                action = None
                for attempt in range(2):
                    try:
                        resp = await asyncio.wait_for(
                            self.context.llm_generate(
                                chat_provider_id=provider.meta().id,
                                prompt=f"当前环境状态：\n{env}\n请根据状态决定行动。",
                                system_prompt=""
                            ),
                            timeout=15.0
                        )
                        text = resp.completion_text or ""
                        match = UPDATE_PATTERN.search(text)
                        if match:
                            action = match.group(1).strip()
                            break
                        else:
                            logger.warning(f"[后台] 未解析指令，重试 {attempt+1}/2")
                    except asyncio.TimeoutError:
                        logger.error("[后台] LLM 调用超时")
                    except Exception as e:
                        logger.error(f"[后台] LLM 调用异常: {e}")
                    await asyncio.sleep(1)
                
                if action is None:
                    action = "停留"
                    logger.info("[后台] 使用降级指令: 停留")
                
                async with self._lock:
                    await self._apply_update(action)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"[后台] 未捕获异常: {e}", exc_info=True)
    
    # ------------------ 消息交互命令 ------------------
    @filter.on_llm_request()
    async def inject_environment(self, event: AstrMessageEvent, req: ProviderRequest):
        if not self.enable_sim:
            return
        real_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        env = await self._get_enhanced_environment(real_time)
        user_msg = req.prompt or event.get_message_str()
        req.prompt = f"{env}\n{user_msg}"
    
    @filter.command("abds_state")
    async def show_state(self, event: AstrMessageEvent):
        async with self._lock:
            real_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            env = await self._get_enhanced_environment(real_time)
            extra = f" | 目的地: {self.destination}" if self.destination else ""
            msg = f"📍 星野状态: {self.current_location}{extra}\n{env}"
        await event.reply(msg)
    
    @filter.command("abds_stats")
    async def show_stats(self, event: AstrMessageEvent):
        async with self._lock:
            s = self.state
            stats = (
                f"🍽️饥饿 {s.hunger:.0f}/100 | 💧口渴 {s.thirst:.0f}/100 | ⚡精力 {s.energy:.0f}/100 | 😴困倦 {s.sleepiness:.0f}/100\n"
                f"🎲无聊 {s.boredom:.0f}/100 | 💔孤独 {s.loneliness:.0f}/100 | 🧼卫生 {s.hygiene:.0f}/100 | 🛡️安全 {s.safety:.0f}/100\n"
                f"🤝友好 {s.friendliness:.0f}/100 | 🔍好奇 {s.curiosity:.0f}/100\n"
                f"❤️健康 {s.health:.0f}/100 | 💪体能 {s.stamina:.0f}/100 | 😰压力 {s.stress:.0f}/100 | 🧠认知 {s.cognitive_pool:.0f}/100\n"
                f"😊情绪效价 {s.valence:.2f} | ⚡唤醒 {s.arousal:.2f} | 🛡️情绪稳定 {s.emotional_stability:.2f}\n"
                f"🏆社交能量 {s.social_energy:.0f} | 🤝亲密度 {s.relationship_intimacy:.2f} | 🔍好奇心驱力 {s.curiosity_drive:.2f}"
            )
        await event.reply(stats)
    
    @filter.command("abds_weather")
    async def show_weather(self, event: AstrMessageEvent):
        if self.weather:
            await event.reply(f"🌤️ {self.weather.current_weather}\n{self.weather.get_description()}")
        else:
            await event.reply("天气系统未启用")
    
    @filter.command("abds_npcs")
    async def show_npcs(self, event: AstrMessageEvent):
        if self.npc_manager:
            nearby = self.npc_manager.get_nearby_npcs(self.current_coord[0], self.current_coord[1], 20)
            if nearby:
                lines = [f"{n['avatar']}{n['name']} {n['distance_km']}km" for n in nearby]
                await event.reply("👥 附近NPC：\n" + "\n".join(lines))
            else:
                await event.reply("附近没有NPC")
        else:
            await event.reply("NPC系统未启用")
    
    @filter.command("abds_personality")
    async def show_personality(self, event: AstrMessageEvent):
        s = self.state
        msg = (
            "🧬 人格特质 (大五):\n"
            f"开放性: {s.openness:.2f}  | 尽责性: {s.conscientiousness:.2f}\n"
            f"外向性: {s.extraversion:.2f}  | 宜人性: {s.agreeableness:.2f}\n"
            f"神经质: {s.neuroticism:.2f}\n"
            "⚖️ 价值观权重:\n" +
            "\n".join([f"  {k}: {v:.2f}" for k, v in s.values.items()]) +
            "\n📈 技能等级:\n" +
            "\n".join([f"  {k}: {v:.1f}" for k, v in s.skills.items()]) +
            f"\n🌍 世界观复杂度: {s.worldview_complexity:.1f}"
        )
        await event.reply(msg)
    
    @filter.command("abds_memory")
    async def show_memory(self, event: AstrMessageEvent):
        async with self._lock:
            if self.state.key_events:
                recent = self.state.key_events[-3:]
                lines = [f"- {ev.get('desc','')} (强度:{ev.get('intensity',0):.1f})" for ev in recent]
                await event.reply("📖 近期关键记忆印记：\n" + "\n".join(lines))
            else:
                await event.reply("暂无深刻记忆印记。")
    
    async def terminate(self):
        logger.info("[阿拜多斯] 正在关闭并保存状态...")
        self._stop_event.set()
        if self._bg_task and not self._bg_task.done():
            self._bg_task.cancel()
            try:
                await asyncio.wait_for(self._bg_task, timeout=5.0)
            except asyncio.TimeoutError:
                logger.warning("[阿拜多斯] 后台任务取消超时")
            except asyncio.CancelledError:
                pass
        self._save_backup()
        logger.info("[阿拜多斯] 插件已卸载")