import asyncio
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import Page, async_playwright

from student.board import Board
from student.clue_rules import validate_clue

GAME = "https://codenames.typeowl.ru"
Strategy = Callable[[Board], str]


async def attach_button(page: Page, get_clue: Strategy) -> None:
    """Добавить на страницу кнопку, которая получает шифр из Python."""
    lock = asyncio.Lock()

    async def suggest(source: dict[str, object], board: Board) -> dict[str, str]:
        """Вызвать стратегию для текущей доски и проверить ответ перед показом капитану."""
        url = urlsplit(page.url)
        if source["frame"] != page.main_frame or (url.scheme, url.netloc) != (
            "https",
            "codenames.typeowl.ru",
        ):
            return {"error": "Откройте игровую комнату."}
        if lock.locked():
            return {"error": "Дождитесь предыдущей подсказки."}
        async with lock:
            try:
                clue = await asyncio.to_thread(get_clue, board)
                return {"clue": validate_clue(clue, board)}
            except Exception as error:
                print(f"Ошибка get_clue: {error}", flush=True)
                return {"error": str(error) or "Не удалось получить шифр."}

    await page.expose_binding("suggestCaptainClue", suggest)
    await page.add_init_script(path=Path(__file__).with_name("button.js"))


async def run(get_clue: Strategy) -> None:
    """Открыть игру в Chromium и обслуживать кнопку до закрытия вкладки."""
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=False)
        page = await browser.new_page(no_viewport=True)
        await attach_button(page, get_clue)
        async with page.expect_event("close", timeout=0):
            await page.goto(GAME, wait_until="domcontentloaded")


def play(get_clue: Strategy) -> None:
    """Запустить браузер из обычного Python-скрипта, передав ему функцию стратегии."""
    asyncio.run(run(get_clue))
