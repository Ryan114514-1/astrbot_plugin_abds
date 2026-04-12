# 🌵 阿拜多斯实时演算系统 · AstrBot 插件

[![AstrBot](https://img.shields.io/badge/AstrBot-Plugin-blue)](https://github.com/Soulter/AstrBot)
[![Version](https://img.shields.io/badge/version-1.0.0-green)](https://github.com/Ryan114514-1/astrbot_plugin_abds)
[![License](https://img.shields.io/badge/license-MIT-orange)](LICENSE)

> 为星野人格注入阿拜多斯实时演算系统，让星野拥有自己的生活。

本插件专为 **AstrBot** 设计，通过调用独立的 DeepSeek API 模拟《蔚蓝档案》中阿拜多斯高中的环境变化，并自动解析星野的【动作】序列，实现角色沉浸式互动。

---

## ✨ 功能特性

- **🌍 动态环境生成**  
  每次对话前自动生成当前环境描述（位置、附近人物、灯光、空气），注入到用户消息前。

- **🤖 动作序列捕获**  
  从星野的回复中提取 `[ 动作1 | 动作2 | ... ]` 格式的动作，用于驱动下一轮环境演化。

- **🔁 状态持久化**  
  每个会话独立维护环境状态，支持跨轮对话的记忆推进。

- **🛠 管理命令**  
  - `/abds_state`：查看当前会话的环境与动作记录  
  - `/abds_clear`：重置当前会话状态

- **⚙️ 可视化配置**  
  在 AstrBot Web 后台即可配置 API 密钥、模型、温度等参数。

---

## 📦 安装

### 前置要求
- AstrBot ≥ 4.17.0
- DeepSeek API 密钥（[申请地址](https://platform.deepseek.com/)）

### 方式一：手动安装（推荐）

1. 进入 AstrBot 的 **数据存储路径**（可在 Web 后台「配置 → 系统」查看）。
2. 打开 `plugins` 文件夹，新建目录 `astrbot_plugin_abds`。
3. 将本仓库中的 `main.py`、`metadata.yaml`、`_conf_schema.json` 三个文件复制到该目录。
4. 重启 AstrBot。

### 方式二：通过 Git 克隆

```bash
cd /path/to/astrbot/data/plugins
git clone https://github.com/Ryan114514-1/astrbot_plugin_abds.git
```

然后重启机器人。

---

## 🔧 配置说明

插件加载后，在 AstrBot Web 管理后台的 **「插件」** 页面找到 **「阿拜多斯」**，点击「配置」即可设置以下参数：

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `deepseek_api_key` | string | (空) | **必填**，DeepSeek API 密钥 |
| `deepseek_api_url` | string | `https://api.deepseek.com/v1/chat/completions` | API 请求地址 |
| `deepseek_model` | string | `deepseek-chat` | 使用的模型名称 |
| `max_tokens` | int | 200 | 生成环境描述的最大 token 数 |
| `temperature` | float | 0.7 | 生成随机性，0~1 |
| `enable_simulation` | bool | true | 是否启用环境注入 |

> ⚠️ 请务必将 DeepSeek API Key 填入，否则插件将使用默认降级环境。

---

## 🎮 使用示例

### 对话流程

1. **用户发送消息**（例如：“星野，放学一起去便利店吗？”）
2. 插件在消息前自动注入环境描述，实际传给 LLM 的 prompt 为：
   ```
   [ 阿拜多斯教学楼 | 附近有人（1）：白子 | 灯光：明亮 | 空气：清新 ] 星野，放学一起去便利店吗？
   ```
3. 星野（LLM）回复时可附带动作序列：
   ```
   [ 走向校门口 | 回头对白子招手 ] 好啊，等我一下！
   ```
4. 插件捕获 `走向校门口|回头对白子招手`，保存用于下一轮环境生成；用户仅看到：
   ```
   好啊，等我一下！
   ```

### 管理命令

- **查看状态**  
  ```
  /abds_state
  ```
  回复示例：
  ```
  环境: [ 阿拜多斯便利店 | 附近有人（1）：白子 | 灯光：明亮 | 空气：清新 ]
  上次动作: 走向校门口|回头对白子招手
  ```

- **重置状态**  
  ```
  /abds_clear
  ```
  回复：`阿拜多斯状态已重置。`

---

## 📁 文件结构

```
astrbot_plugin_abds/
├── main.py               # 插件核心代码
├── metadata.yaml         # 插件元数据（名称、版本、作者）
├── _conf_schema.json     # 配置项架构（用于Web后台渲染）
└── README.md             # 本文件
```

---

## 🛠 开发与调试

若需本地调试或二次开发，可参考以下步骤：

1. 将 AstrBot 配置为开发模式。
2. 修改代码后，在 Web 后台点击「重新加载插件」即可热重载。
3. 日志前缀为 `[阿拜多斯]`，可通过控制台观察插件运行状态。

---

## ❓ 常见问题

### Q：插件加载失败，报错 `missing 1 required positional argument: 'config'`？
**A：** 请确保 `main.py` 中的构造函数签名已改为 `def __init__(self, context: Context, config: AstrBotConfig = None)`。本仓库已修复。

### Q：配置时提示 `不受支持的配置类型 integer`？
**A：** 请检查 `_conf_schema.json` 中是否使用了 `integer` 而非 `int`，`number` 而非 `float`。本仓库已修正。

### Q：没有 DeepSeek API 怎么办？
**A：** 插件依赖外部 LLM API，若不填写密钥将使用固定的降级环境。如需更好的体验，建议注册 DeepSeek 获取免费额度。

---

## 🤝 贡献

欢迎提交 Issue 或 Pull Request。  
本项目遵循 MIT 协议，请自由使用、修改。

---

## 📄 许可

[MIT License](LICENSE)

---

**为星野带来更真实的阿拜多斯日常，感谢使用！** 🌟
```
