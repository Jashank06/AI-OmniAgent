"""
human_simulator.py
──────────────────
Ultra-realistic human behavior simulation for browser automation.
Goes far beyond basic random delays — this module creates genuinely
human-like interactions that fool even advanced behavioral analysis.

Features:
  ✓ Bézier curve mouse movements with acceleration/deceleration
  ✓ Natural typing with per-key timing, typos, and corrections
  ✓ Intelligent scrolling with reading pauses
  ✓ Think-time simulation based on cognitive complexity
  ✓ Click position variation within target elements
  ✓ Session behavior patterns (idle, focus/blur)

Usage:
    from tools.human_simulator import HumanSimulator
    human = HumanSimulator(page)
    await human.type_like_human(selector, "Hello World")
    await human.click_like_human(selector)
    await human.scroll_and_read()
    await human.think(complexity="medium")
"""

import asyncio
import math
import random
from typing import Optional

from playwright.async_api import Page, Locator


# ── Keyboard Layout for Realistic Typing ──────────────────────────────────────
# Keys on the home row are typed faster than keys far from home row
HOME_ROW = set("asdfghjkl;")
TOP_ROW = set("qwertyuiop[]")
BOTTOM_ROW = set("zxcvbnm,./")
NUMBER_ROW = set("1234567890-=")

# Common typo pairs (keys that are adjacent on QWERTY)
TYPO_PAIRS = {
    'a': 's', 's': 'a', 'd': 'f', 'f': 'd', 'g': 'h', 'h': 'g',
    'j': 'k', 'k': 'j', 'l': ';', 'e': 'r', 'r': 'e', 't': 'y',
    'y': 't', 'u': 'i', 'i': 'u', 'o': 'p', 'n': 'm', 'm': 'n',
    'c': 'v', 'v': 'c', 'b': 'n',
}


def _bezier_point(t: float, p0: tuple, p1: tuple, p2: tuple, p3: tuple) -> tuple:
    """Calculate a point on a cubic Bézier curve at parameter t."""
    x = (1-t)**3 * p0[0] + 3*(1-t)**2*t * p1[0] + 3*(1-t)*t**2 * p2[0] + t**3 * p3[0]
    y = (1-t)**3 * p0[1] + 3*(1-t)**2*t * p1[1] + 3*(1-t)*t**2 * p2[1] + t**3 * p3[1]
    return (x, y)


def _generate_bezier_path(
    start: tuple[float, float],
    end: tuple[float, float],
    steps: int = 25,
) -> list[tuple[float, float]]:
    """
    Generate a natural-looking mouse path using cubic Bézier curves.
    Includes slight overshoot and micro-correction at the end.
    """
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    distance = math.sqrt(dx**2 + dy**2)

    # Control points with randomized offsets for natural curvature
    offset_factor = min(distance * 0.3, 150)

    cp1 = (
        start[0] + dx * random.uniform(0.2, 0.4) + random.uniform(-offset_factor, offset_factor),
        start[1] + dy * random.uniform(0.1, 0.3) + random.uniform(-offset_factor, offset_factor),
    )
    cp2 = (
        start[0] + dx * random.uniform(0.6, 0.8) + random.uniform(-offset_factor/2, offset_factor/2),
        start[1] + dy * random.uniform(0.7, 0.9) + random.uniform(-offset_factor/2, offset_factor/2),
    )

    # Add slight overshoot (2-5 pixels past target)
    overshoot = random.uniform(2, 5)
    overshoot_angle = math.atan2(dy, dx)
    overshoot_end = (
        end[0] + overshoot * math.cos(overshoot_angle),
        end[1] + overshoot * math.sin(overshoot_angle),
    )

    # Main path (with overshoot)
    path = []
    for i in range(steps):
        t = i / (steps - 1)
        # Ease-in-out timing (slow start, fast middle, slow end)
        t = t * t * (3 - 2 * t)
        point = _bezier_point(t, start, cp1, cp2, overshoot_end)
        path.append(point)

    # Micro-correction: 3-4 small steps back to actual target
    correction_steps = random.randint(3, 5)
    for i in range(1, correction_steps + 1):
        t = i / correction_steps
        cx = overshoot_end[0] + (end[0] - overshoot_end[0]) * t
        cy = overshoot_end[1] + (end[1] - overshoot_end[1]) * t
        path.append((cx + random.uniform(-0.5, 0.5), cy + random.uniform(-0.5, 0.5)))

    return path


class HumanSimulator:
    """Simulates realistic human browser interactions."""

    def __init__(self, page: Page):
        self.page = page
        self._last_mouse_x = random.randint(200, 800)
        self._last_mouse_y = random.randint(200, 500)
        self._typing_speed_wpm = random.uniform(45, 75)  # Varies per "session"
        self._fatigue_factor = 1.0  # Increases over time

    # ── Mouse Movement ────────────────────────────────────────────────────

    async def move_mouse_to(self, x: float, y: float):
        """Move mouse along a natural Bézier curve to (x, y)."""
        start = (self._last_mouse_x, self._last_mouse_y)
        end = (x, y)

        distance = math.sqrt((end[0]-start[0])**2 + (end[1]-start[1])**2)
        steps = max(15, int(distance / 8))  # More steps for longer distances

        path = _generate_bezier_path(start, end, steps=steps)

        for px, py in path:
            await self.page.mouse.move(px, py)
            # Variable speed: slower at start and end, faster in middle
            await asyncio.sleep(random.uniform(0.005, 0.025))

        self._last_mouse_x = x
        self._last_mouse_y = y

    async def click_like_human(
        self,
        selector: str,
        *,
        double_click: bool = False,
        right_click: bool = False,
    ):
        """
        Click an element with human-like behavior:
        1. Move mouse naturally to the element
        2. Click at a slightly random position within the element
        3. Small delay before and after click
        """
        element = self.page.locator(selector).first
        bbox = await element.bounding_box()

        if not bbox:
            # Fallback: try direct click
            await element.click()
            return

        # Click at a random position within the element (not perfect center)
        target_x = bbox["x"] + bbox["width"] * random.uniform(0.25, 0.75)
        target_y = bbox["y"] + bbox["height"] * random.uniform(0.3, 0.7)

        # Move mouse naturally
        await self.move_mouse_to(target_x, target_y)

        # Brief hesitation before clicking (100-300ms)
        await asyncio.sleep(random.uniform(0.1, 0.3))

        if double_click:
            await self.page.mouse.dblclick(target_x, target_y)
        elif right_click:
            await self.page.mouse.click(target_x, target_y, button="right")
        else:
            await self.page.mouse.click(target_x, target_y)

        # Brief pause after clicking
        await asyncio.sleep(random.uniform(0.15, 0.4))

    async def click_element(self, element, *, move_first: bool = True):
        """Click a Playwright element/locator directly with human-like behavior."""
        if isinstance(element, Locator):
            bbox = await element.bounding_box()
        else:
            bbox = await element.bounding_box()

        if bbox and move_first:
            target_x = bbox["x"] + bbox["width"] * random.uniform(0.25, 0.75)
            target_y = bbox["y"] + bbox["height"] * random.uniform(0.3, 0.7)
            await self.move_mouse_to(target_x, target_y)
            await asyncio.sleep(random.uniform(0.1, 0.3))
            await self.page.mouse.click(target_x, target_y)
        else:
            try:
                await element.click(timeout=5000)
            except Exception:
                # Force click if intercepted by sticky headers/overlays
                await element.click(force=True)

        await asyncio.sleep(random.uniform(0.15, 0.4))

    # ── Typing ────────────────────────────────────────────────────────────

    def _key_delay(self, char: str) -> float:
        """Calculate typing delay for a specific character based on keyboard position."""
        base = 60.0 / (self._typing_speed_wpm * 5)  # seconds per character

        # Home row is fastest
        lower = char.lower()
        if lower in HOME_ROW:
            multiplier = random.uniform(0.7, 1.0)
        elif lower in TOP_ROW or lower in BOTTOM_ROW:
            multiplier = random.uniform(0.9, 1.3)
        elif lower in NUMBER_ROW:
            multiplier = random.uniform(1.1, 1.6)
        elif char == ' ':
            multiplier = random.uniform(0.5, 0.9)  # Space is fast (thumb)
        elif char.isupper():
            multiplier = random.uniform(1.2, 1.8)  # Shift key adds time
        else:
            multiplier = random.uniform(1.0, 1.5)

        # Apply fatigue
        multiplier *= self._fatigue_factor

        return base * multiplier

    async def type_like_human(
        self,
        selector: str,
        text: str,
        *,
        click_first: bool = True,
        clear_first: bool = False,
        typo_probability: float = 0.03,
    ):
        """
        Type text with ultra-realistic human cadence:
        - Variable per-key timing based on keyboard position
        - Occasional typos with backspace correction
        - Burst-pause patterns (type fast for a few chars, then pause)
        - Fatigue simulation (slightly slower over time)
        """
        if click_first:
            try:
                await self.click_like_human(selector)
            except Exception:
                await self.page.click(selector)

        if clear_first:
            await self.page.keyboard.press("Meta+a" if random.random() > 0.5 else "Control+a")
            await asyncio.sleep(random.uniform(0.1, 0.3))
            await self.page.keyboard.press("Backspace")
            await asyncio.sleep(random.uniform(0.2, 0.5))

        # Simulate burst typing: type N chars fast, then pause
        burst_length = random.randint(3, 8)
        chars_in_burst = 0

        for i, char in enumerate(text):
            # Occasional typo (type wrong key, pause, backspace, retype)
            if (random.random() < typo_probability
                    and char.lower() in TYPO_PAIRS
                    and i > 2):  # Don't typo at start
                wrong_char = TYPO_PAIRS[char.lower()]
                if char.isupper():
                    wrong_char = wrong_char.upper()

                await self.page.keyboard.type(wrong_char)
                await asyncio.sleep(random.uniform(0.15, 0.4))  # Notice the mistake
                await self.page.keyboard.press("Backspace")
                await asyncio.sleep(random.uniform(0.08, 0.2))

            # Type the correct character
            await self.page.keyboard.type(char)
            delay = self._key_delay(char)
            await asyncio.sleep(delay)

            chars_in_burst += 1

            # Burst-pause pattern
            if chars_in_burst >= burst_length:
                # Short micro-pause between bursts
                await asyncio.sleep(random.uniform(0.2, 0.6))
                burst_length = random.randint(3, 10)
                chars_in_burst = 0

            # Increase fatigue slightly
            self._fatigue_factor = min(1.3, self._fatigue_factor + 0.0005)

    async def type_in_field(self, selector: str, text: str):
        """Shortcut: click field, clear it, type text naturally."""
        await self.type_like_human(selector, text, click_first=True, clear_first=True)

    # ── Scrolling ─────────────────────────────────────────────────────────

    async def scroll_down(self, pixels: int = 300, smooth: bool = True):
        """Scroll down with variable speed (simulates mousewheel)."""
        if smooth:
            # Scroll in small increments with variable speed
            scrolled = 0
            while scrolled < pixels:
                chunk = random.randint(40, 120)
                chunk = min(chunk, pixels - scrolled)
                await self.page.mouse.wheel(0, chunk)
                scrolled += chunk
                await asyncio.sleep(random.uniform(0.03, 0.1))
        else:
            await self.page.mouse.wheel(0, pixels)

    async def scroll_up(self, pixels: int = 200):
        """Occasional scroll up (humans sometimes scroll back)."""
        scrolled = 0
        while scrolled < pixels:
            chunk = random.randint(30, 80)
            chunk = min(chunk, pixels - scrolled)
            await self.page.mouse.wheel(0, -chunk)
            scrolled += chunk
            await asyncio.sleep(random.uniform(0.03, 0.08))

    async def scroll_and_read(
        self,
        total_scrolls: int = 3,
        read_time_range: tuple = (1.5, 4.0),
    ):
        """
        Scroll through page content naturally:
        - Scroll a bit, pause (reading), scroll more
        - Occasionally scroll back up slightly
        """
        for i in range(total_scrolls):
            # Scroll down
            scroll_amount = random.randint(200, 500)
            await self.scroll_down(scroll_amount, smooth=True)

            # Read pause
            await asyncio.sleep(random.uniform(*read_time_range))

            # 20% chance to scroll back up slightly
            if random.random() < 0.2:
                await self.scroll_up(random.randint(50, 150))
                await asyncio.sleep(random.uniform(0.5, 1.5))

    # ── Think / Wait ──────────────────────────────────────────────────────

    async def think(self, complexity: str = "medium"):
        """
        Simulate human thinking time based on task complexity.

        Levels:
          - "quick"  : 0.5 - 1.5s (just clicking a button)
          - "medium" : 1.5 - 4.0s (reading a short text)
          - "long"   : 3.0 - 8.0s (reading a job description)
          - "deep"   : 5.0 - 15.0s (deciding whether to apply)
        """
        ranges = {
            "quick": (0.5, 1.5),
            "medium": (1.5, 4.0),
            "long": (3.0, 8.0),
            "deep": (5.0, 15.0),
        }
        min_s, max_s = ranges.get(complexity, (1.5, 4.0))
        await asyncio.sleep(random.uniform(min_s, max_s))

    async def between_actions(self):
        """Natural pause between distinct actions (e.g., after applying to a job)."""
        await asyncio.sleep(random.uniform(2.0, 6.0))

    async def between_jobs(self):
        """Longer pause between job applications (simulates browsing/deciding)."""
        base_delay = random.uniform(
            90,   # 1.5 minutes minimum
            240,  # 4 minutes maximum
        )
        # Add some extra randomness
        jitter = random.uniform(-20, 30)
        delay = max(60, base_delay + jitter)
        minutes = delay / 60
        print(f"   ⏳ Waiting {minutes:.1f} minutes before next job (human behavior)...")
        await asyncio.sleep(delay)

    # ── Session Behavior ──────────────────────────────────────────────────

    async def warmup_browse(self):
        """
        Browse the page casually before taking action.
        Simulates a human who just landed on the page and is looking around.
        """
        # Small random mouse movements
        for _ in range(random.randint(2, 5)):
            x = self._last_mouse_x + random.randint(-200, 200)
            y = self._last_mouse_y + random.randint(-150, 150)
            x = max(50, min(x, 1800))
            y = max(50, min(y, 900))
            await self.move_mouse_to(x, y)
            await asyncio.sleep(random.uniform(0.3, 1.0))

        # Scroll a bit
        await self.scroll_and_read(total_scrolls=random.randint(1, 3))

    async def idle_behavior(self):
        """
        Simulate brief idle moments that humans naturally have:
        - Moving mouse slightly
        - Brief pauses
        """
        action = random.choice(["mouse_jitter", "pause", "small_scroll"])

        if action == "mouse_jitter":
            x = self._last_mouse_x + random.randint(-30, 30)
            y = self._last_mouse_y + random.randint(-20, 20)
            await self.move_mouse_to(max(10, x), max(10, y))

        elif action == "pause":
            await asyncio.sleep(random.uniform(1.0, 3.0))

        elif action == "small_scroll":
            await self.scroll_down(random.randint(50, 150))

    # ── Utility ───────────────────────────────────────────────────────────

    async def close_popup(self, selectors: list[str]):
        """Try to close popups/modals using a list of possible selectors."""
        for sel in selectors:
            try:
                element = self.page.locator(sel).first
                if await element.is_visible(timeout=2000):
                    await self.click_element(element)
                    await asyncio.sleep(random.uniform(0.5, 1.5))
                    return True
            except Exception:
                continue
        return False

    async def wait_for_navigation(self, timeout: int = 15000):
        """Wait for page navigation with human-like patience."""
        try:
            await self.page.wait_for_load_state("domcontentloaded", timeout=timeout)
            # Extra wait for dynamic content
            await asyncio.sleep(random.uniform(1.0, 2.5))
        except Exception:
            await asyncio.sleep(2.0)

    async def safe_fill(self, selector: str, value: str):
        """Safely fill a field — tries human typing first, falls back to fill()."""
        try:
            await self.type_like_human(selector, value, clear_first=True, typo_probability=0.0)
        except Exception:
            try:
                await self.page.fill(selector, value)
            except Exception:
                pass

    async def select_dropdown(self, selector: str, value: str):
        """Select a dropdown option with human-like interaction."""
        await self.click_like_human(selector)
        await self.think("quick")
        try:
            await self.page.select_option(selector, value=value, timeout=3000)
        except Exception:
            try:
                await self.page.select_option(selector, label=value, timeout=3000)
            except Exception:
                # Try clicking the option directly
                option = self.page.locator(f"option:has-text('{value}')").first
                await self.click_element(option)
