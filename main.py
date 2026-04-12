from __future__ import annotations

import asyncio
import json
import re
from typing import Optional, Tuple, Dict, Any

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.provider import ProviderRequest, LLMResponse
from astrbot.api.star import Context, Star, register
from astrbot.api.all import AstrBotConfig


PLUGIN_NAME = "astrbot_plugin_abds"
PLUGIN_AUTHOR = "Ryan114514"
PLUGIN_VERSION = "1.0.0"
PLUGIN_DESC = "为星野人格注入阿拜多斯实时演算系统，让星野拥有自己的生活。"


@register(
    name=PLUGIN_NAME,
    author=PLUGIN_AUTHOR,
    desc=PLUGIN_DESC,
    version=PLUGIN_VERSION,
)
class AbydosSimulationPlugin(Star):
    """阿拜多斯实时演算插件

    调用独立的 DeepSeek API 模拟环境变化，并处理星野的动作序列。
    - 用户消息前添加环境信息：[ 阿拜多斯教学楼|附近有人（0）：无|灯光：明亮|空气：清新 ]
    - 从星野回复中提取【动作】序列，用于下一次环境演算
    - 过滤掉动作部分，仅将对话内容返回给用户
    """

    def __init__(self, context: Context, config: AstrBotConfig = None):
        super().__init__(context)

        # 兼容框架未传入 config 的情况
        if config is None:
            try:
                config = context.get_config()
            except:
                config = {}

        # 从配置文件读取
        self.api_key = config.get("deepseek_api_key", "")
        self.api_url = config.get("deepseek_api_url", "https://api.deepseek.com/v1/chat/completions")
        self.model = config.get("deepseek_model", "deepseek-chat")
        self.max_tokens = config.get("max_tokens", 200)
        self.temperature = config.get("temperature", 0.7)
        self.enable_simulation = config.get("enable_simulation", True)

        # 状态存储：每个会话维护独立的环境状态
        self.session_states: Dict[str, Dict[str, Any]] = {}

        if not self.api_key:
            logger.warning("[阿拜多斯] 未配置 DeepSeek API Key，插件将无法正常工作。")
        else:
            logger.info(f"[阿拜多斯] 插件初始化完成，模型: {self.model}")

    # ─────────────────────────────────────────────
    # 辅助函数：调用 DeepSeek API 生成环境 / 演算动作
    # ─────────────────────────────────────────────
    async def _call_deepseek(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """调用 DeepSeek API 获取响应"""
        if not self.api_key:
            return "阿拜多斯教学楼|附近无人|灯光：昏暗|空气：沉闷"  # 默认降级环境

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "stream": False
        }

        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                async with session.post(self.api_url, headers=headers, json=payload) as resp:
                    if resp.status != 200:
                        error_text = await resp.text()
                        logger.error(f"[阿拜多斯] API 请求失败: {resp.status} - {error_text}")
                        return "阿拜多斯教学楼|附近无人|灯光：昏暗|空气：沉闷"
                    data = await resp.json()
                    return data["choices"][0]["message"]["content"].strip()
        except Exception as e:
            logger.error(f"[阿拜多斯] API 调用异常: {e}")
            return "阿拜多斯教学楼|附近无人|灯光：昏暗|空气：沉闷"

    def _parse_action_sequence(self, text: str) -> Tuple[str, str]:
        """从星野回复中提取【动作】序列和实际对话内容。
        假设星野的格式为：[ 动作1|动作2|动作3 ] + 对话内容
        返回 (动作序列字符串, 过滤后对话内容)
        """
        # 匹配开头的 [ ... ] 部分，可能包含换行和空格
        pattern = r'^\s*\[\s*([^\[\]]*?)\s*\]\s*(.*)$'
        match = re.match(pattern, text, re.DOTALL)
        if match:
            actions = match.group(1).strip()
            dialogue = match.group(2).strip()
            return actions, dialogue
        # 如果没有匹配，返回空动作，对话内容不变
        return "", text

    # ─────────────────────────────────────────────
    # 环境演算核心逻辑
    # ─────────────────────────────────────────────
    async def _generate_environment(self, session_id: str, last_actions: str = "") -> str:
        """生成当前环境描述字符串，格式：[ 位置|附近人物|灯光|空气 ]"""
        state = self.session_states.get(session_id, {})

        system_prompt = (
            "你是一个阿拜多斯高中校园环境模拟器。根据上一条动作序列（如果有），"
            "推理出当前星野所处的环境状态。输出必须严格遵循以下格式，不要添加任何额外文字：\n"
            "[ 具体位置|附近人物描述（含数量）|灯光状态|空气状态 ]\n"
            "例如：[ 阿拜多斯教学楼|附近有人（0）：无|灯光：明亮|空气：清新 ]\n"
            "位置可以是：教学楼、操场、便利店、图书馆、校门口、回家路上等。\n"
            "人物是星野可能遇到的同学，如白子、星野、老师等。\n"
            "根据动作序列合理推进时间和地点。"
        )

        if last_actions:
            user_prompt = f"上一组动作序列：{last_actions}\n请生成执行这些动作后星野所在的新环境。"
        else:
            # 初始环境
            user_prompt = "这是第一次对话，请生成一个初始环境，星野刚放学，在教学楼附近。"

        response = await self._call_deepseek(user_prompt, system_prompt)

        # 简单校验格式，若不正确则用默认值
        if not re.match(r'^\[.*\]$', response):
            logger.warning(f"[阿拜多斯] 环境格式异常，使用默认值。返回内容: {response}")
            response = "[ 阿拜多斯教学楼|附近有人（0）：无|灯光：明亮|空气：清新 ]"

        # 更新状态缓存（简单存储最新环境字符串）
        self.session_states[session_id] = {
            "last_environment": response,
            "last_actions": last_actions
        }
        return response

    # ─────────────────────────────────────────────
    # 钩子1：在 LLM 请求前修改 prompt，添加环境信息
    # ─────────────────────────────────────────────
    @filter.on_llm_request()
    async def inject_environment(self, event: AstrMessageEvent, req: ProviderRequest):
        """在用户消息前注入阿拜多斯环境描述"""
        if not self.enable_simulation:
            return

        session_id = event.get_session_id() or event.unified_msg_origin or "default"
        user_message = req.prompt or event.get_message_str()

        # 获取上次保存的动作序列（如果有）
        state = self.session_states.get(session_id, {})
        last_actions = state.get("last_actions", "")

        # 生成当前环境
        environment = await self._generate_environment(session_id, last_actions)

        # 修改 prompt：环境 + 用户消息
        new_prompt = f"{environment} {user_message}"
        req.prompt = new_prompt

        logger.info(f"[阿拜多斯] 环境注入: {environment}")

    # ─────────────────────────────────────────────
    # 钩子2：在 LLM 响应后处理，提取动作并过滤内容
    # ─────────────────────────────────────────────
    @filter.on_llm_response()
    async def handle_response(self, event: AstrMessageEvent, response: LLMResponse):
        """提取星野的动作序列，过滤后返回纯净对话"""
        if not self.enable_simulation:
            return

        if response.is_chunk:
            return  # 暂不处理流式输出，只处理完整响应

        ai_text = response.completion_text
        if not ai_text:
            return

        # 解析动作序列和对话内容
        actions, dialogue = self._parse_action_sequence(ai_text)

        session_id = event.get_session_id() or event.unified_msg_origin or "default"

        if actions:
            logger.info(f"[阿拜多斯] 捕获动作序列: {actions}")
            # 保存动作序列，供下次环境生成使用
            if session_id in self.session_states:
                self.session_states[session_id]["last_actions"] = actions
            else:
                self.session_states[session_id] = {"last_actions": actions}

        # 替换响应内容为纯净对话
        response.completion_text = dialogue or ai_text  # 若解析失败则保留原样

    # ─────────────────────────────────────────────
    # 管理命令（可选）
    # ─────────────────────────────────────────────
    @filter.command("abds_state")
    async def show_state(self, event: AstrMessageEvent):
        """查看当前会话的阿拜多斯状态（调试用）"""
        session_id = event.get_session_id() or event.unified_msg_origin or "default"
        state = self.session_states.get(session_id, {})
        env = state.get("last_environment", "无环境记录")
        actions = state.get("last_actions", "无动作记录")
        await event.reply(f"环境: {env}\n上次动作: {actions}")

    @filter.command("abds_clear")
    async def clear_state(self, event: AstrMessageEvent):
        """重置当前会话的阿拜多斯状态"""
        session_id = event.get_session_id() or event.unified_msg_origin or "default"
        if session_id in self.session_states:
            del self.session_states[session_id]
        await event.reply("阿拜多斯状态已重置。")

    async def terminate(self):
        """插件卸载时清理资源"""
        self.session_states.clear()
        logger.info("[阿拜多斯] 插件已卸载，状态已清空。")