# bot.py
import discord
import httpx
import asyncio
import os

# ── 設定 ──────────────────────────────────────────
DISCORD_TOKEN = "ここにBotトークン"
OLLAMA_HOST   = "http://localhost:11434"
MODEL_NAME    = "qwen2.5"          # ollama list で確認したモデル名
BOT_PREFIX    = "!"                # !chat で呼び出す場合
MENTION_MODE  = True               # Trueならメンション、Falseなら全メッセージに反応
# ──────────────────────────────────────────────────

intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)

# 会話履歴をチャンネルごとに保持
histories: dict[int, list[dict]] = {}

async def query_ollama(channel_id: int, user_message: str) -> str:
    if channel_id not in histories:
        histories[channel_id] = []

    histories[channel_id].append({"role": "user", "content": user_message})

    payload = {
        "model": MODEL_NAME,
        "messages": histories[channel_id],
        "stream": False,
    }

    async with httpx.AsyncClient(timeout=120.0) as http:
        res = await http.post(f"{OLLAMA_HOST}/api/chat", json=payload)
        res.raise_for_status()
        data = res.json()

    reply = data["message"]["content"]
    histories[channel_id].append({"role": "assistant", "content": reply})

    # 履歴が長くなりすぎたら古いものを削除（直近20ターン）
    if len(histories[channel_id]) > 40:
        histories[channel_id] = histories[channel_id][-40:]

    return reply

@client.event
async def on_ready():
    print(f"✅ Logged in as {client.user}")

@client.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    # メンションモード：Botへのメンション時だけ反応
    if MENTION_MODE:
        if client.user not in message.mentions:
            return
        user_text = message.content.replace(f"<@{client.user.id}>", "").strip()
    else:
        # プレフィックスモード：!chat <text>
        if not message.content.startswith(f"{BOT_PREFIX}chat "):
            return
        user_text = message.content[len(f"{BOT_PREFIX}chat "):].strip()

    if not user_text:
        await message.reply("メッセージを入力してください。")
        return

    # 「入力中...」表示
    async with message.channel.typing():
        try:
            reply = await query_ollama(message.channel.id, user_text)
        except httpx.ConnectError:
            reply = "❌ Ollamaに接続できません。`ollama serve` が起動しているか確認してください。"
        except Exception as e:
            reply = f"❌ エラー: {e}"

    # Discordの2000文字制限を考慮
    if len(reply) > 1900:
        for i in range(0, len(reply), 1900):
            await message.reply(reply[i:i+1900])
    else:
        await message.reply(reply)

client.run(DISCORD_TOKEN)
