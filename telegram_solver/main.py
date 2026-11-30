"""Entry point for the local Telegram and screenshot homework solver."""
import asyncio
import logging
from dataclasses import replace
from pathlib import Path
from typing import Any

from config import Config
from ai_providers import create_solver
from screenshots import watch_screenshots
from storage import choose_output_directory, write_solution

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
# HTTPX logs complete Telegram API URLs at INFO level; those URLs contain the bot token.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
log = logging.getLogger("solver")


async def process_queue(app_data: dict, solver: Any):
    queue = app_data["queue"]
    while True:
        item = await queue.get()
        data, mime, source = item[:3]
        notify_chat_id = item[3] if len(item) > 3 else None
        try:
            if not app_data["state"]["on"]:
                log.info("Зображення пропущено: режим OFF (%s)", source)
                continue
            log.info("Аналіз зображення: %s", source)
            if mime is None:
                result = await asyncio.to_thread(solver.solve_text, data)
            else:
                result = await asyncio.to_thread(solver.solve, data, mime)
            path = write_solution(app_data["output_dir"], source, result, app_data["config"].write_mode)
            log.info("Результат записано: %s", path)
            if notify_chat_id and app_data.get("bot"):
                await app_data["bot"].send_message(chat_id=notify_chat_id, text=f"Розбір готовий і записаний у файл:\n{path}")
        except Exception as exc:
            log.exception("Не вдалося обробити зображення (%s): %s", source, exc)
            if notify_chat_id and app_data.get("bot"):
                try:
                    await app_data["bot"].send_message(
                        chat_id=notify_chat_id,
                        text=f"Не вдалося обробити завдання через AI-провайдера. Помилка: {exc}\nНадішліть це фото ще раз трохи пізніше.",
                    )
                except Exception:
                    log.exception("Не вдалося повідомити Telegram-користувача про помилку")
        finally:
            queue.task_done()


async def console_input(app_data: dict):
    print("\nКонсольний режим готовий. Вводьте завдання; порожній рядок завершує його.")
    print("Команди: /status — стан, /quit — завершити програму. Для багаторядкового тексту натисніть Enter на порожньому рядку після останнього рядка.\n")
    while True:
        try:
            first = await asyncio.to_thread(input, "Завдання> ")
        except (EOFError, KeyboardInterrupt):
            return
        text = first.strip()
        if not text:
            continue
        if text.lower() in {"/quit", "/exit"}:
            return
        if text.lower() == "/status":
            state = app_data["state"]
            print(f"Стан: {'ON' if state['on'] else 'OFF'} | Файл: {app_data['output_dir'] / 'розвʼязок.txt'} | Скриншоти: {'увімкнено' if state['watching'] else 'вимкнено'}")
            continue
        if text.lower() == "/on":
            app_data["state"]["on"] = True
            print("Стан: ON")
            continue
        if text.lower() == "/off":
            app_data["state"]["on"] = False
            print("Стан: OFF")
            continue
        lines = [first]
        while True:
            try:
                line = await asyncio.to_thread(input, "...    ")
            except (EOFError, KeyboardInterrupt):
                return
            if not line.strip():
                break
            lines.append(line)
        if not app_data["state"]["on"]:
            print("Режим OFF: завдання не надіслано. Увімкніть його командою /on у Telegram або перезапустіть програму.")
            continue
        await app_data["queue"].put(("\n".join(lines).strip(), None, "Console"))
        print("Текстове завдання додано в чергу.")


async def run(config: Config, output_dir: Path):
    solver = create_solver(config)
    app_data = {"config": config, "output_dir": output_dir, "queue": asyncio.Queue(), "state": {"on": True, "watching": False}}
    app = None
    if config.telegram_token:
        from telegram_bot import build_application
        app = build_application(config.telegram_token)
        app.bot_data.update(app_data)
        app_data = app.bot_data
        app_data["bot"] = app.bot
        await app.initialize()
        await app.start()
        await app.updater.start_polling(drop_pending_updates=True)
        log.info("Telegram-бот запущено; AI: %s; стан ON; папка результату: %s", config.ai_provider, output_dir)
    else:
        log.info("Запущено без Telegram; AI: %s; доступний консольний режим, папка результату: %s", config.ai_provider, output_dir)
    tasks = [asyncio.create_task(process_queue(app_data, solver)),
             asyncio.create_task(watch_screenshots(config.screenshot_dir, config.screenshot_enabled, app_data["queue"], set(), app_data["state"]))]
    try:
        await console_input(app_data)
    finally:
        for task in tasks:
            task.cancel()
        if app:
            await app.updater.stop()
            await app.stop()
            await app.shutdown()


def main():
    config = Config.from_env()
    required_key_name = {
        "gemini": "GEMINI_API_KEY",
        "openai": "OPENAI_API_KEY",
        "deepseek": "DEEPSEEK_API_KEY",
    }[config.ai_provider]
    if not config.active_api_key():
        print(f"Для AI_PROVIDER={config.ai_provider} заповніть {required_key_name} у файлі .env.")
        print("Ключ потрібен лише для вибраного AI-провайдера; ключі інших сервісів можна не вводити.")
        print("TELEGRAM_BOT_TOKEN необовʼязковий: без нього доступний режим консолі й скриншотів.")
        print("Скопіюйте .env.example у .env і заповніть потрібні ключі. Не надсилайте .env до Git.")
        return
    output_dir = choose_output_directory()
    if not config.screenshot_dir:
        raw_screenshots = input("Шлях до папки скриншотів (Enter — пропустити): ").strip().strip('"')
        if raw_screenshots:
            config = replace(config, screenshot_dir=Path(raw_screenshots).expanduser(), screenshot_enabled=True)
    elif config.screenshot_enabled:
        log.info("Папку скриншотів задано в .env: %s", config.screenshot_dir)
    try:
        asyncio.run(run(config, output_dir))
    except KeyboardInterrupt:
        log.info("Роботу зупинено користувачем.")
    except Exception as exc:
        log.exception("Застосунок зупинився через помилку: %s", exc)


if __name__ == "__main__":
    main()
