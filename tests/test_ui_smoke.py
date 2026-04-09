"""Optional browser smoke tests for key HTMX interactions."""

from __future__ import annotations

import tempfile
import threading
from contextlib import closing
from socket import socket

import pytest
from werkzeug.serving import make_server

from app import create_app
from models.tasks import TaskStore
from models.workouts import WorkoutStore

playwright = pytest.importorskip("playwright.sync_api")


def _free_port() -> int:
    with closing(socket()) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture
def live_app():
    """Run the Flask app on a temporary local port for browser tests."""
    with tempfile.TemporaryDirectory() as tmpdir:
        app = create_app()
        app.config["LOG_DIR"] = tmpdir
        app.config["TESTING"] = True

        store = TaskStore(tmpdir)
        for idx in range(18):
            store.add_task(f"Task {idx + 1}", "Personal")
            task_id = int(store.tasks.iloc[-1]["id"])
            store.add_subtask(task_id, f"Subtask {idx + 1}")

        store.add_task("Focus Task", "Work")
        focus_task_id = int(store.tasks.iloc[-1]["id"])
        store.add_subtask(focus_task_id, "Important follow-up")

        workout_store = WorkoutStore(tmpdir)
        workout_store.add_workout("Basketball", duration=30, notes="seed workout")

        port = _free_port()
        server = make_server("127.0.0.1", port, app)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        try:
            yield f"http://127.0.0.1:{port}"
        finally:
            server.shutdown()
            thread.join(timeout=2)


@pytest.fixture
def browser_page():
    """Launch a headless Chromium page, or skip if the browser binary is unavailable."""
    try:
        with playwright.sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 1200})
            yield page
            browser.close()
    except Exception as exc:  # pragma: no cover - environment-dependent
        pytest.skip(f"Playwright browser unavailable: {exc}")


class TestUiSmoke:
    def test_task_pane_scroll_is_preserved_on_expand(self, browser_page, live_app):
        browser_page.goto(live_app, wait_until="networkidle")
        browser_page.wait_for_selector("#task-sections .task-columns-window")

        before = browser_page.evaluate(
            """() => {
                const win = document.querySelector('#task-sections .task-columns-window');
                win.scrollTop = 350;
                return win.scrollTop;
            }"""
        )

        browser_page.locator("#task-sections .task-columns-window .expand-toggle").nth(3).click()
        browser_page.wait_for_load_state("networkidle")
        browser_page.wait_for_timeout(150)

        after = browser_page.evaluate(
            "document.querySelector('#task-sections .task-columns-window').scrollTop"
        )

        assert before == 350
        assert after > 250
        assert abs(after - before) < 120

    def test_shortlist_add_and_complete_stays_in_sync(self, browser_page, live_app):
        browser_page.goto(live_app, wait_until="networkidle")
        browser_page.wait_for_selector("#task-sections .task-card-wrapper")

        browser_page.locator("#task-sections .expand-toggle").last.click()
        browser_page.wait_for_load_state("networkidle")
        browser_page.wait_for_selector(".subtask-panel")

        expanded_panel = browser_page.locator(".subtask-panel").first
        expanded_panel.get_by_title("Add to shortlist").click()
        browser_page.wait_for_load_state("networkidle")
        browser_page.wait_for_selector("#shortlist-section .shortlist-item")

        shortlist_copy = browser_page.locator("#shortlist-section .shortlist-item").first
        assert shortlist_copy.locator(".shortlist-title").inner_text() == "Important follow-up"
        assert "Focus Task" in shortlist_copy.locator(".shortlist-meta").inner_text()

        with browser_page.expect_response(
            lambda response: (
                response.request.method == "POST"
                and "/subtasks/" in response.url
                and response.url.endswith("/toggle")
            )
        ):
            shortlist_copy.locator(".task-toggle").click(force=True)
        browser_page.wait_for_selector(
            "#shortlist-section .shortlist-item .shortlist-title",
            state="hidden",
        )

        assert (
            browser_page.locator("#shortlist-section .shortlist-item")
            .filter(has_text="Important follow-up")
            .count()
            == 0
        )
        assert expanded_panel.locator(".subtask-title.done").filter(has_text="Important follow-up").count() == 1

    def test_home_workout_add_updates_card_and_chart(self, browser_page, live_app):
        browser_page.goto(live_app, wait_until="networkidle")
        browser_page.wait_for_selector("#workout-section")
        browser_page.wait_for_selector("#workout-type-select")

        initial_chart_src = browser_page.locator("#workout-chart-thumbnail-img").get_attribute("src")

        browser_page.select_option("#workout-type-select", "Home workout")
        browser_page.fill('input[name="reps"]', "12")
        browser_page.fill('input[name="set_count"]', "4")
        browser_page.locator('#home-workout-fields select[name="exercise"]').select_option("Pushups")
        browser_page.locator('#workout-form button[type="submit"]').click()
        browser_page.wait_for_load_state("networkidle")
        browser_page.wait_for_timeout(200)

        pushups_card = browser_page.locator("#workout-section .workout-card").filter(has_text="Pushups").first
        assert pushups_card.count() >= 1
        assert "12 reps" in pushups_card.locator(".workout-detail").inner_text()

        updated_chart_src = browser_page.locator("#workout-chart-thumbnail-img").get_attribute("src")
        assert updated_chart_src is not None
        assert updated_chart_src != initial_chart_src
