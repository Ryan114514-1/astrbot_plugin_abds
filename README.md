# Shiroko Life - 白子的阿拜多斯生活模拟插件 (AstrBot)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)
[![AstrBot](https://img.shields.io/badge/AstrBot-Plugin-green)](https://github.com/AstrBot-Dev/AstrBot)

让《蔚蓝档案》中的白子（砂狼白子）在阿拜多斯的沙漠中真正“活”过来 —— 一个持续更新的环境感知后台插件。

> 🏜️ **每分钟 15 次，与真实时间同步**  
> 她不发消息，只是在呼吸、感受、存在于那片沙漠之中。

---

## ✨ 功能特点

- **⏱️ 高频环境刷新**：每 4 秒（每分钟 15 次）调用 DeepSeek API，获取阿拜多斯校园及周边沙漠的**全面感官描述**。
- **🕰️ 真实时间同步**：环境描述会根据系统当前时间自动推断游戏内的昼夜、光线变化。
- **🔌 非侵入式设计**：纯后台运行，**不主动向 QQ 群或私聊输出任何内容**，只更新内部状态。
- **🤖 与白子机器人无缝对接**：通过插件间 API 将最新环境传递给您的白子对话模块，由对话模块决定是否向用户透露。
- **📦 单文件即用**：一个 `.py` 文件放入 AstrBot 插件目录即可工作，零额外依赖（除 `aiohttp` 外，AstrBot 已内置）。

---

## 📁 文件结构
