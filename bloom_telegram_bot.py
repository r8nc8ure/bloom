#!/usr/bin/env python3
"""Inline Telegram bot for the Bloom animation. Python 3.9+; no packages required."""
import getpass
import json
import os
import subprocess
import re
import sys
import time
import urllib.error
import urllib.request

BOT_USERNAME = "loveusmmmm_bot"
MINI_APP_URL = "https://t.me/loveusmmmm_bot?startapp"
SITE_URL = "https://bloom-for-you-ihlj86.whtrxr8nc8ure.chatgpt.site"
GIFT_TEXT = "<i>для тебя 🌸</i>"


class APIError(Exception):
    def __init__(self, status, description):
        self.status = status
        self.description = description
        super().__init__(f"Telegram API {status}: {description}")


class Telegram:
    def __init__(self, token):
        self._token = token

    def call(self, method, payload=None, timeout=40):
        body = json.dumps(payload or {}, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{self._token}/{method}",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                result = json.load(response)
        except urllib.error.HTTPError as e:
            try:
                result = json.loads(e.read().decode("utf-8"))
            except (ValueError, UnicodeError):
                raise APIError(e.code, "HTTP error") from None
        except (urllib.error.URLError, TimeoutError):
            raise ConnectionError("Не удалось подключиться к Telegram.") from None

        if not result.get("ok"):
            description = str(result.get("description", "Unknown error"))
            description = description.replace(self._token, "[скрыто]")
            raise APIError(result.get("error_code", 0), description)
        return result["result"]


def gift_keyboard(url, share=False):
    rows = [[{"text": "открыть", "url": url}]]
    if share:
        rows.append([{"text": "Поделиться подарком", "switch_inline_query": ""}])
    return {"inline_keyboard": rows}


def gift_result(url):
    return {
        "type": "article",
        "id": "bloom-gift-v1",
        "title": "для тебя 🌸",
        "description": "Отправить анимированную розу",
        "input_message_content": {
            "message_text": GIFT_TEXT,
            "parse_mode": "HTML",
        },
        "reply_markup": gift_keyboard(url),
    }


def handle_update(api, update, url):
    inline = update.get("inline_query")
    if inline:
        api.call("answerInlineQuery", {
            "inline_query_id": inline["id"],
            "results": [gift_result(url)],
            "cache_time": 1,
            "is_personal": True,
        })
        print("✓ Подарок доступен в списке inline-результатов.")
        return

    msg = update.get("message") or {}
    chat = msg.get("chat") or {}
    cmd = (msg.get("text") or "").strip().split(maxsplit=1)
    if chat.get("type") == "private" and cmd and cmd[0].split("@")[0] in ("/start", "/help"):
        api.call("sendMessage", {
            "chat_id": chat["id"],
            "text": GIFT_TEXT,
            "parse_mode": "HTML",
            "reply_markup": gift_keyboard(url, share=True),
        })


def extract_token(text):
    # Accept either the token alone or the entire BotFather message.
    matches = re.findall(r"(?<![A-Za-z0-9_])\d{5,}:[A-Za-z0-9_-]{20,}(?![A-Za-z0-9_-])", text)
    return matches[0] if len(set(matches)) == 1 else None


def token_from_clipboard():
    if os.name != "nt":
        return None
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
             "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; Get-Clipboard -Raw"],
            capture_output=True, encoding="utf-8", errors="replace", timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return extract_token(result.stdout) if result.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def get_token():
    while True:
        print("\nСкопируй токен или сообщение BotFather в буфер обмена (Ctrl+C).")
        choice = input("Нажми Enter для чтения из буфера, либо введи 2 для ручного ввода: ").strip()
        if choice == "2":
            token = extract_token(getpass.getpass("Токен бота (скрытый ввод): "))
        else:
            token = token_from_clipboard()
        if token:
            print("✓ Токен получен. Проверяю подключение к Telegram...")
            return token
        print("Токен не найден. Скопируй именно сообщение с API-токеном и попробуй снова.")


def run():
    print("=" * 48)
    print("BLOOM • Telegram Inline Bot")
    print("=" * 48)
    print("Токен вводится локально, не отображается и не сохраняется.")
    print("Убедись, что /setinline включён через @BotFather.\n")
    token = get_token()

    api = Telegram(token)
    me = api.call("getMe", timeout=15)
    if me.get("username", "").lower() != BOT_USERNAME.lower():
        raise ValueError(f"Этот токен принадлежит другому боту. Нужен @{BOT_USERNAME}.")
    if not me.get("supports_inline_queries"):
        raise ValueError("Inline Mode выключен. В @BotFather введи /setinline, выбери своего бота и задай подсказку.")

    print(f"\nБот @{BOT_USERNAME} подключён.")
    print("1 — открывать Mini App Telegram (если настроен в BotFather)")
    print("2 — открывать сайт напрямую")
    choice = input("Выбери вариант [1]: ").strip()
    url = SITE_URL if choice == "2" else MINI_APP_URL
    print(f"\nГотово! Открой переписку и напиши @{BOT_USERNAME} пробел.")
    print("Выбери результат «для тебя 🌸» — он отправится с кнопкой.")
    print("Также можно открыть чат с ботом, нажать Start и «Поделиться подарком».")
    print("Не закрывай окно, пока отправляешь подарок. Ctrl+C — остановка.\n")
    offset = None
    while True:
        try:
            payload = {"timeout": 25, "allowed_updates": ["inline_query", "message"]}
            if offset is not None:
                payload["offset"] = offset
            updates = api.call("getUpdates", payload, timeout=40)
            for update in updates:
                offset = update["update_id"] + 1
                try:
                    handle_update(api, update, url)
                except APIError as exc:
                    print(f"Не удалось обработать обновление: {exc}")
        except APIError as exc:
            if exc.status in (401, 403, 409):
                if exc.status == 409:
                    print("Конфликт: уже запущен другой экземпляр бота или установлен webhook.")
                    print("Останови другой экземпляр. Не запускай два скрипта одновременно.")
                raise
            print(f"{exc}. Повтор через 5 секунд.")
            time.sleep(5)
        except ConnectionError:
            print("Связь с Telegram прервалась. Повтор через 5 секунд.")
            time.sleep(5)


if __name__ == "__main__":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(errors="replace")
        run()
    except KeyboardInterrupt:
        print("\nБот остановлен.")
    except (APIError, ConnectionError, ValueError) as exc:
        print(f"\nОшибка: {exc}")
        try:
            input("Нажми Enter для выхода...")
        except EOFError:
            pass
