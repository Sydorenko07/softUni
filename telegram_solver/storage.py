"""Output path validation and UTF-8 solution file writing."""
from datetime import datetime
from pathlib import Path
import threading

OUTPUT_NAME = "розвʼязок.txt"
_lock = threading.Lock()


def prepare_directory(raw: str | Path) -> Path:
    path = Path(raw).expanduser().resolve()
    path.mkdir(parents=True, exist_ok=True)
    probe = path / ".write_test"
    probe.write_text("ok", encoding="utf-8")
    probe.unlink()
    return path


def choose_output_directory() -> Path:
    # Keep the answer file beside the repository when launched from its app subfolder.
    fallback = Path(__file__).resolve().parent.parent
    while True:
        raw = input(f"Папка вашого навчального проєкту для {OUTPUT_NAME} [Enter = {fallback}]: ").strip().strip('"')
        try:
            chosen = prepare_directory(raw or fallback)
            print(f"Результат записуватиметься в: {chosen / OUTPUT_NAME}")
            return chosen
        except (OSError, ValueError) as exc:
            print(f"Не вдалося використати папку: {exc}")
            try:
                fallback = prepare_directory(Path.home() / "HomeworkSolver")
                print(f"Можна натиснути Enter для запасної папки: {fallback}")
            except OSError:
                print("Введіть інший доступний шлях.")


def write_solution(directory: Path, source: str, solution: str, mode: str) -> Path:
    directory = prepare_directory(directory)
    path = directory / OUTPUT_NAME
    stamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    block = f"{'=' * 72}\nЧас: {stamp}\nДжерело: {source}\n\n{solution.strip()}\n\n"
    with _lock:
        with path.open("w" if mode == "overwrite" else "a", encoding="utf-8", newline="\n") as file:
            file.write(block)
    return path
