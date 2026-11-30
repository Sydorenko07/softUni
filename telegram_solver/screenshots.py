"""Simple polling watcher for screenshots, with no extra watcher dependency."""
import asyncio
import logging
from pathlib import Path

log = logging.getLogger(__name__)
EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


async def watch_screenshots(folder: Path | None, enabled: bool, queue: asyncio.Queue, seen: set[str], state: dict):
    state["watching"] = bool(enabled and folder)
    if not enabled or not folder:
        return
    try:
        folder.mkdir(parents=True, exist_ok=True)
        for item in folder.iterdir():
            if item.is_file():
                seen.add(str(item.resolve()))
    except OSError as exc:
        state["watching"] = False
        log.error("Не вдалося відкрити папку скриншотів %s: %s", folder, exc)
        return
    log.info("Стежу за скриншотами в %s", folder)
    while True:
        if state["on"]:
            try:
                for item in folder.iterdir():
                    if not item.is_file() or item.suffix.lower() not in EXTENSIONS or item.name.startswith("~"):
                        continue
                    key = str(item.resolve())
                    if key in seen:
                        continue
                    try:
                        if item.name == "розвʼязок.txt" or item.name == "розв'язок.txt":
                            continue
                        size = item.stat().st_size
                        await asyncio.sleep(0.35)
                        if item.stat().st_size != size:
                            continue
                        data = item.read_bytes()
                        if data:
                            seen.add(key)
                            await queue.put((data, _mime(item.suffix), "Screenshot"))
                            log.info("Нове зображення в черзі: %s", item.name)
                    except (OSError, PermissionError) as exc:
                        log.warning("Не вдалося прочитати %s: %s", item.name, exc)
            except OSError as exc:
                log.warning("Помилка перегляду папки скриншотів: %s", exc)
        await asyncio.sleep(2)


def _mime(suffix: str) -> str:
    return {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}[suffix.lower()]
