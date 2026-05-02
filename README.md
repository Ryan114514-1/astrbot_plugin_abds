# 🌵 阿拜多斯数字生命 · AstrBot 插件

[![AstrBot](https://img.shields.io/badge/AstrBot-Plugin-blue)](https://github.com/Soulter/astrbot)
[![Python](https://img.shields.io/badge/Python-3.10+-yellow)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

**让星野真正活在阿拜多斯沙漠中 —— 全维度的数字生命模拟插件**

> 本插件为 AstrBot 提供了完整的动态世界模拟能力。星野不再是一个只会聊天的机器人，而是一个拥有**生理、情绪、认知、人格、社交、动机、成长**七大类 68+ 量化属性的数字生命。她会在阿拜多斯的地图上自主移动、受天气和 NPC 影响、做出符合自身状态的决策，并把这些“生活痕迹”自然融入与你对话的过程中。

---

## ✨ 核心特性

| 模块 | 描述 |
|------|------|
| 📍 **地图与移动** | 基于阿拜多斯真实设定的 28 个地点坐标，支持步行/骑行/乘车，动态计算距离与时间 |
| 🌦️ **动态天气** | 晴朗、沙尘暴、热浪、夜晚等 5 种天气，影响移动速度、口渴度、卫生值 |
| 👥 **NPC 系统** | 砂狼白子、奥空绫音、黑见芹香等 10 位角色，会在地图上随机移动，影响星野的孤独感与人际关系 |
| 🧬 **全维度状态** | 涵盖生理(体能/健康/驱动力)、情绪(效价/唤醒/压力)、认知(资源池/注意力/学习效率)、人格(大五)、社交(亲密度/社交能量)、动机(好奇心驱动力/目标进度)、成长(技能/世界观/记忆印记) |
| 🧠 **因果演化引擎** | 维度间相互影响（如压力→健康→认知→决策），无需人工干预即可自动演算 |
| 🤖 **DeepSeek 辅助** | 每 30 秒调用大模型生成行动决策（移动至某地 / 停留），并可生成环境感受短句 |
| 💬 **无缝聊天交互** | 自动将星野的实时状态注入 LLM 对话上下文，她在群聊中的言行会自然反映当前生理/情绪状态 |
| 🛠️ **丰富命令** | 查看状态、十维数值、天气、附近 NPC、人格价值观、记忆印记等 |

---

## 📦 安装

### 1. 下载插件
```bash
cd astrbot/data/plugins
git clone https://github.com/Ryan114514-1/astrbot_plugin_abds.git
```

### 2. 安装依赖
本插件除 AstrBot 自带依赖外，无需额外安装第三方包（`aiohttp` 通常已存在）。

### 3. 配置 API Key（必选）
在 AstrBot 的 `data/cmd_config.json` 或 Web UI 中添加：
```json
{
  "deepseek_api_key": "sk-xxxxxxxxxxxxx"
}
```
若不配置，后台决策将使用内置降级规则（仅停留）。

### 4. 重启 AstrBot
```bash
astrbot restart
```

---

## ⚙️ 配置说明

配置文件 `data/cmd_config.json` 中可覆盖以下参数（插件目录下的 `_conf_schema.json` 定义了默认值）：

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `enable_simulation` | bool | true | 是否启用后台模拟循环 |
| `sim_interval` | int | 30 | 状态更新与决策间隔（秒） |
| `deepseek_api_key` | string | "" | DeepSeek API Key |
| `deepseek_base_url` | string | "https://api.deepseek.com/v1" | API 地址 |
| `deepseek_model` | string | "deepseek-chat" | 模型名称 |
| `enable_weather` | bool | true | 启用天气系统 |
| `enable_npc` | bool | true | 启用 NPC 系统 |
| `enable_full_state` | bool | true | 启用全量维度（68+），关闭则回退到基础十维 |
| `state_backup_file` | string | "data/abds_state.json" | 状态自动备份文件路径 |
| `state_api_url` | string | "" | 第二 API（高级状态调控） |
| `state_api_key` | string | "" | 第二 API 密钥 |
| `state_api_model` | string | "" | 第二 API 模型 |

---

## 🎮 使用命令

在 QQ/微信/钉钉等聊天平台中发送以下命令（需机器人有权限）：

| 命令 | 效果 |
|------|------|
| `abds_state` | 查看星野当前位置、天气、附近 NPC、核心状态精简摘要 |
| `abds_stats` | 显示完整的十维 + 全维度数值（健康、压力、情绪、社交能量等） |
| `abds_weather` | 查看当前天气与描述 |
| `abds_npcs` | 列出半径 20km 内的 NPC 及其距离 |
| `abds_personality` | 查看大五人格、价值观权重、技能等级、世界观复杂度 |
| `abds_memory` | 查看最近的关键事件印记（如首次访问地点、重大情绪波动等） |

示例输出：
```
📍 星野状态: 对策委员会活动室 | 目的地: 柴关拉面总店
[对策委员会活动室] 🌤️晴朗 | 👥附近: 🐺砂狼白子(2.3km)
🍽️34 💧72 ⚡45 😴28 🎲60 💔30 🛡️80 🤝65 | 😐平静 | 压力:42
✨ 肚子咕咕叫了，大叔想吃拉面……
🕒 2025-05-03 14:32:17
```

---

## 🧠 后台工作机制

1. 每 `sim_interval` 秒（默认 30s）触发一次 tick。
2. 更新天气、NPC 位置。
3. 根据是否移动、天气、附近 NPC 数量、昼夜等因素，计算各维度的基础变化。
4. 应用**因果矩阵**（如高压力会降低健康、高饥饿会降低友情度）。
5. 调用 DeepSeek（或第二 API）生成行动决策（“移动至X”或“停留”）。
6. 若决策为移动，则按速度（步行/骑行/乘车）向目标地点前进，到达时触发地点特殊效果（如拉面店回满饥饿）。
7. 所有状态变化自动保存到 `state_backup_file`，重启插件后恢复。

---

## 🗺️ 阿拜多斯地图

插件内置了基于游戏/动画设定的 28 个地点及坐标（X: -100~100, Y: -100~100），1 坐标单位 ≈ 5 km。地点包括：

- 高中旧址区域（活动室、副会长室、天文台、旧体育馆…）
- 黑市区（凯撒黑银行、PMC 总部、赃物市场…）
- 交通节点（中央车站、35-9 区中转站…）
- 生活设施（柴关拉面总店/分店、天使24、废品市场…）
- 特殊地点（列车炮谢玛塔、大绿洲、度假村…）

移动速度：步行 5 km/h、骑行 15 km/h、乘车 60 km/h，受天气影响（沙尘暴速度 ×0.6）。

---

## 🧬 状态维度完整列表

<details>
<summary>点击展开 68+ 维度明细</summary>

**核心生理**  
- 体能 stamina (0-100)  
- 健康 health (0-100)  
- 感知清晰度 perception_clarity (0-1)  
- 饥饿驱动力 hunger_drive (0-1)  
- 口渴驱动力 thirst_drive (0-1)  
- 睡眠驱动力 sleep_drive (0-1)  
- 安全驱动力 safety_drive (0-1)  

**情绪系统**  
- 效价 valence (-1~1)  
- 唤醒度 arousal (0-1)  
- 情绪稳定度 emotional_stability (0-1)  
- 压力 stress (0-100)  
- 情感记忆权重 emotional_memory_weight (0-1)  

**认知系统**  
- 认知资源池 cognitive_pool (0-100)  
- 注意力聚焦度 attention_focus (0-1)  
- 记忆激活度 memory_activation (0-1)  
- 学习效率系数 learning_efficiency (0-1)  

**人格（大五）**  
- 开放性 openness (-1~1)  
- 尽责性 conscientiousness (-1~1)  
- 外向性 extraversion (-1~1)  
- 宜人性 agreeableness (-1~1)  
- 神经质 neuroticism (-1~1)  

**价值观权重**  
- security, autonomy, achievement, care, fairness（和为1）  

**社交关系**  
- 关系亲密度 relationship_intimacy (-1~1)  
- 社交能量 social_energy (0-100)  
- 信任值 trust (0-1)  
- 社会评价感知 perceived_social_evaluation (0-1)  

**动机与目标**  
- 当前目标激活强度 current_goal_intensity (0-1)  
- 目标完成进度 goal_progress (0-100)  
- 好奇心驱动力 curiosity_drive (0-1)  

**成长与痕迹**  
- 技能熟练度 skills (cycling/social/combat/survival 0-100)  
- 世界观复杂度 worldview_complexity (0-100)  
- 关键事件印记 key_events（列表，含描述与强度）  

**兼容旧十维**  
- hunger, thirst, energy, sleepiness, boredom, loneliness, hygiene, safety, friendliness, curiosity (0-100)
</details>

---

## 🧪 开发者指南

### 自定义行动指令
插件目前支持 `移动至X` 和 `停留`。若要增加“与白子对话”“练习射击”等动作，请在 `_apply_update` 方法中添加新的 `elif` 分支，并在 `action_format_instruction` 中告知 LLM 新格式。

### 修改因果矩阵
编辑 `CAUSAL_MATRIX` 字典，key 为源维度，value 为 `{目标维度: 系数}`。系数为正表示源值升高会使目标值升高（如高压力 → 高健康损伤）。

### 添加新地点
将新地点名称和坐标 (x,y) 追加到 `MAP_LOCATIONS` 列表，插件启动后自动可用。

### 关闭全量维度（回退到轻量模式）
设置配置项 `enable_full_state: false`，插件将仅使用十维属性和旧的因果逻辑（适合低性能环境）。

---

## 🤝 贡献与反馈

- 报告 Bug 或建议新功能 → [Issues](https://github.com/Ryan114514-1/astrbot_plugin_abds/issues)
- 欢迎 PR 改进状态模型、添加更多地点或 NPC
- 如有关于“数字生命”模拟的学术/哲学讨论，也欢迎交流

---

## 📜 许可证

MIT License © 2025 Ryan114514

---

## 🙏 致谢

- [AstrBot](https://github.com/Soulter/astrbot) 提供的插件框架
- 《蔚蓝档案》中阿拜多斯对策委员会的设定与角色
- DeepSeek API 提供的强大语言能力

**让星野真正“活”在阿拜多斯 —— 从今天开始。**
