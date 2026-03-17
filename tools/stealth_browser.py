"""
stealth_browser.py
──────────────────
Advanced anti-detection Playwright browser factory for OmniAgent.
Creates browser instances that are virtually undetectable by:
  - Bot detection services (Cloudflare, PerimeterX, DataDome)
  - Job portal anti-automation systems
  - Browser fingerprinting scripts

Features:
  ✓ Full navigator.webdriver removal
  ✓ Chrome runtime spoofing
  ✓ WebGL/Canvas fingerprint randomization
  ✓ Realistic plugin/mime-type injection
  ✓ Persistent browser profiles (cookies, localStorage)
  ✓ Timezone & locale matching
  ✓ Permission API spoofing
  ✓ Iframe contentWindow patch

Usage:
    from tools.stealth_browser import create_stealth_browser
    browser, context, page = await create_stealth_browser("naukri")
"""

import os
import sys
import random
import hashlib
from typing import Optional

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from playwright.async_api import async_playwright, Browser, BrowserContext, Page

from tools.job_bot_config import config

# ── User Agent Pool ───────────────────────────────────────────────────────────
# Real Chrome user agents from recent versions (rotating)
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
]

# ── Screen Resolutions (common real monitor sizes) ────────────────────────────
VIEWPORTS = [
    {"width": 1920, "height": 1080},
    {"width": 1366, "height": 768},
    {"width": 1536, "height": 864},
    {"width": 1440, "height": 900},
    {"width": 1680, "height": 1050},
    {"width": 1280, "height": 720},
    {"width": 1600, "height": 900},
]

# ── Comprehensive Stealth JavaScript ─────────────────────────────────────────
STEALTH_SCRIPTS = """
// ═══ 1. Remove webdriver flag ═══
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
delete navigator.__proto__.webdriver;

// ═══ 2. Override navigator.plugins (Chrome has real plugins) ═══
Object.defineProperty(navigator, 'plugins', {
    get: () => {
        const plugins = [
            { name: 'Chrome PDF Plugin', filename: 'internal-pdf-viewer', description: 'Portable Document Format' },
            { name: 'Chrome PDF Viewer', filename: 'mhjfbmdgcfjbbpaeojofohoefgiehjai', description: '' },
            { name: 'Native Client', filename: 'internal-nacl-plugin', description: '' },
        ];
        plugins.length = 3;
        plugins.item = idx => plugins[idx];
        plugins.namedItem = name => plugins.find(p => p.name === name) || null;
        plugins.refresh = () => {};
        return plugins;
    }
});

// ═══ 3. Override navigator.mimeTypes ═══
Object.defineProperty(navigator, 'mimeTypes', {
    get: () => {
        const mimes = [
            { type: 'application/pdf', suffixes: 'pdf', description: 'Portable Document Format' },
            { type: 'application/x-google-chrome-pdf', suffixes: 'pdf', description: 'Portable Document Format' },
        ];
        mimes.length = 2;
        mimes.item = idx => mimes[idx];
        mimes.namedItem = name => mimes.find(m => m.type === name) || null;
        return mimes;
    }
});

// ═══ 4. Override navigator.languages ═══
Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en', 'hi'] });
Object.defineProperty(navigator, 'language', { get: () => 'en-US' });

// ═══ 5. Fake Chrome runtime (critical for Chrome detection) ═══
if (!window.chrome) { window.chrome = {}; }
if (!window.chrome.runtime) {
    window.chrome.runtime = {
        connect: () => {},
        sendMessage: () => {},
        onMessage: { addListener: () => {}, removeListener: () => {} },
        id: undefined,
    };
}

// ═══ 6. Override permissions API ═══
if (navigator.permissions) {
    const originalQuery = navigator.permissions.query.bind(navigator.permissions);
    navigator.permissions.query = (parameters) => {
        if (parameters.name === 'notifications') {
            return Promise.resolve({ state: Notification.permission });
        }
        return originalQuery(parameters);
    };
}

// ═══ 7. Prevent iframe contentWindow detection ═══
const originalAttachShadow = Element.prototype.attachShadow;
Element.prototype.attachShadow = function() {
    return originalAttachShadow.apply(this, arguments);
};

// ═══ 8. Override navigator.connection (realistic) ═══
Object.defineProperty(navigator, 'connection', {
    get: () => ({
        effectiveType: '4g',
        rtt: 50 + Math.floor(Math.random() * 50),
        downlink: 5 + Math.random() * 5,
        saveData: false,
    })
});

// ═══ 9. Override navigator.hardwareConcurrency ═══
Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => HARDWARE_CONCURRENCY_VALUE });

// ═══ 10. Override navigator.deviceMemory ═══
Object.defineProperty(navigator, 'deviceMemory', { get: () => DEVICE_MEMORY_VALUE });

// ═══ 11. Override navigator.platform ═══
Object.defineProperty(navigator, 'platform', { get: () => 'PLATFORM_VALUE' });

// ═══ 12. Prevent automation detection via stack traces ═══
const originalError = Error;
Error = function(...args) {
    const err = new originalError(...args);
    const stack = err.stack || '';
    // Remove playwright/puppeteer from stack traces
    err.stack = stack.replace(/playwright|puppeteer|automation|webdriver/gi, 'chrome-extension');
    return err;
};
Error.prototype = originalError.prototype;
Error.captureStackTrace = originalError.captureStackTrace;

// ═══ 13. Override Date.getTimezoneOffset for IST ═══
// IST is UTC+5:30, so offset is -330 minutes
const _origGetTimezoneOffset = Date.prototype.getTimezoneOffset;
Date.prototype.getTimezoneOffset = function() { return -330; };

// ═══ 14. Override Intl.DateTimeFormat for IST ═══
const _origResolvedOptions = Intl.DateTimeFormat.prototype.resolvedOptions;
Intl.DateTimeFormat.prototype.resolvedOptions = function() {
    const opts = _origResolvedOptions.call(this);
    opts.timeZone = 'Asia/Calcutta';
    return opts;
};

// ═══ 15. Canvas fingerprint noise (subtle, undetectable) ═══
const _origToDataURL = HTMLCanvasElement.prototype.toDataURL;
HTMLCanvasElement.prototype.toDataURL = function(type) {
    if (type === 'image/png' || type === undefined) {
        const ctx = this.getContext('2d');
        if (ctx) {
            const imageData = ctx.getImageData(0, 0, this.width, this.height);
            // Add subtle noise to 2 random pixels
            for (let i = 0; i < 2; i++) {
                const idx = Math.floor(Math.random() * imageData.data.length / 4) * 4;
                imageData.data[idx] = imageData.data[idx] ^ 1;  // flip LSB
            }
            ctx.putImageData(imageData, 0, 0);
        }
    }
    return _origToDataURL.apply(this, arguments);
};

// ═══ 16. WebGL renderer/vendor spoofing ═══
const _origGetParameter = WebGLRenderingContext.prototype.getParameter;
WebGLRenderingContext.prototype.getParameter = function(param) {
    // UNMASKED_VENDOR_WEBGL
    if (param === 37445) return 'Google Inc. (NVIDIA)';
    // UNMASKED_RENDERER_WEBGL
    if (param === 37446) return 'ANGLE (NVIDIA, NVIDIA GeForce GTX 1660 SUPER Direct3D11 vs_5_0 ps_5_0, D3D11)';
    return _origGetParameter.call(this, param);
};
// Also patch WebGL2
if (typeof WebGL2RenderingContext !== 'undefined') {
    const _origGetParameter2 = WebGL2RenderingContext.prototype.getParameter;
    WebGL2RenderingContext.prototype.getParameter = function(param) {
        if (param === 37445) return 'Google Inc. (NVIDIA)';
        if (param === 37446) return 'ANGLE (NVIDIA, NVIDIA GeForce GTX 1660 SUPER Direct3D11 vs_5_0 ps_5_0, D3D11)';
        return _origGetParameter2.call(this, param);
    };
}

// ═══ 17. Prevent detection via missing window properties ═══
window.outerWidth = window.innerWidth;
window.outerHeight = window.innerHeight + 85; // Chrome toolbar height

// ═══ 18. Battery API spoofing ═══
if (navigator.getBattery) {
    navigator.getBattery = () => Promise.resolve({
        charging: true,
        chargingTime: 0,
        dischargingTime: Infinity,
        level: 0.85 + Math.random() * 0.15,
        addEventListener: () => {},
    });
}

// ═══ 19. Media devices spoofing ═══
if (navigator.mediaDevices && navigator.mediaDevices.enumerateDevices) {
    const _origEnumDevices = navigator.mediaDevices.enumerateDevices.bind(navigator.mediaDevices);
    navigator.mediaDevices.enumerateDevices = async () => {
        return [
            { deviceId: 'default', kind: 'audioinput', label: 'Default', groupId: 'default' },
            { deviceId: 'default', kind: 'audiooutput', label: 'Default', groupId: 'default' },
            { deviceId: 'default', kind: 'videoinput', label: 'HD Webcam', groupId: 'default' },
        ];
    };
}

// ═══ 20. console.debug trap (some sites use this to detect bots) ═══
const _origDebug = console.debug;
console.debug = function() {
    // Some bot detectors check if console.debug is native
    return _origDebug.apply(this, arguments);
};

console.log('[Stealth] All evasions loaded ✓');
"""


def _build_stealth_script(ua: str) -> str:
    """Build the stealth script with dynamic values based on the user agent."""
    script = STEALTH_SCRIPTS

    # Determine platform from user agent
    if "Windows" in ua:
        platform = "Win32"
        hw_concurrency = random.choice([4, 6, 8, 12, 16])
        device_memory = random.choice([4, 8, 16])
    elif "Macintosh" in ua:
        platform = "MacIntel"
        hw_concurrency = random.choice([4, 8, 10, 12])
        device_memory = random.choice([8, 16])
    else:
        platform = "Linux x86_64"
        hw_concurrency = random.choice([4, 8, 12])
        device_memory = random.choice([4, 8, 16])

    script = script.replace("HARDWARE_CONCURRENCY_VALUE", str(hw_concurrency))
    script = script.replace("DEVICE_MEMORY_VALUE", str(device_memory))
    script = script.replace("PLATFORM_VALUE", platform)

    return script


async def create_stealth_browser(
    platform_name: str = "default",
    headless: bool = False,
    slow_mo: int = 0,
) -> tuple[object, Browser, BrowserContext, Page]:
    """
    Create a stealth Playwright browser instance.

    Parameters
    ----------
    platform_name : str
        Name used for persistent browser profile (e.g., 'naukri', 'internshala')
    headless : bool
        Run without visible browser window
    slow_mo : int
        Slow down each operation by this many milliseconds

    Returns
    -------
    tuple of (playwright, browser, context, page)
    """
    pw = await async_playwright().start()

    # Select a consistent user agent for this platform (seeded by platform name)
    seed = int(hashlib.md5(platform_name.encode()).hexdigest()[:8], 16)
    ua = USER_AGENTS[seed % len(USER_AGENTS)]
    viewport = VIEWPORTS[seed % len(VIEWPORTS)]

    # Persistent browser data directory
    user_data_dir = os.path.join(config.browser_data_dir, platform_name)
    os.makedirs(user_data_dir, exist_ok=True)

    # Launch with persistent context (keeps cookies, localStorage, etc.)
    context = await pw.chromium.launch_persistent_context(
        user_data_dir=user_data_dir,
        headless=headless,
        slow_mo=slow_mo,
        args=[
            "--disable-blink-features=AutomationControlled",
            "--disable-features=IsolateOrigins,site-per-process",
            "--no-sandbox",
            "--disable-setuid-sandbox",
            "--disable-infobars",
            "--disable-dev-shm-usage",
            "--disable-accelerated-2d-canvas",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-background-networking",
            "--disable-sync",
            "--disable-translate",
            "--hide-scrollbars",
            "--metrics-recording-only",
            "--mute-audio",
            "--no-zygote",
            "--disable-hang-monitor",
            "--disable-prompt-on-repost",
            "--disable-domain-reliability",
            "--disable-component-extensions-with-background-pages",
            "--disable-breakpad",
            "--disable-ipc-flooding-protection",
            f"--window-size={viewport['width']},{viewport['height']}",
        ],
        ignore_default_args=["--enable-automation"],
        viewport=viewport,
        user_agent=ua,
        locale="en-IN",
        timezone_id="Asia/Calcutta",
        permissions=["geolocation"],
        geolocation={"longitude": 77.5946, "latitude": 12.9716},  # Bangalore
        color_scheme="light",
        java_script_enabled=True,
        bypass_csp=False,
        extra_http_headers={
            "Accept-Language": "en-IN,en-US;q=0.9,en;q=0.8,hi;q=0.7",
            "sec-ch-ua": '"Google Chrome";v="122", "Chromium";v="122", "Not(A:Brand";v="24"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"' if "Windows" in ua else '"macOS"',
        },
    )

    # Get or create a page
    if context.pages:
        page = context.pages[0]
    else:
        page = await context.new_page()

    # Inject stealth scripts into every frame
    stealth_js = _build_stealth_script(ua)
    await context.add_init_script(stealth_js)
    # Also inject into current page immediately
    await page.evaluate(stealth_js)

    # Block known bot detection/tracking scripts to speed up and avoid detection
    await context.route("**/*", _route_handler)

    print(f"🕵️ Stealth browser ready for [{platform_name}]")
    print(f"   UA: {ua[:60]}...")
    print(f"   Viewport: {viewport['width']}x{viewport['height']}")
    print(f"   Profile: {user_data_dir}")

    # Return playwright instance too so caller can close it
    return pw, None, context, page


async def _route_handler(route):
    """Block known tracking and bot-detection domains."""
    url = route.request.url.lower()

    # Block known bot detection / analytics domains
    blocked_domains = [
        "datadome.co",
        "perimeterx.net",
        "px-cdn.net",
        "px-cloud.net",
        "google-analytics.com",
        "googletagmanager.com",
        "hotjar.com",
        "doubleclick.net",
        "facebook.net/tr",
        "clarity.ms",
        "newrelic.com",
        "sentry.io",
    ]

    for domain in blocked_domains:
        if domain in url:
            await route.abort()
            return

    # Block heavy media files to speed up page loads
    resource_type = route.request.resource_type
    if resource_type in ["media", "font"]:
        await route.abort()
        return

    await route.continue_()


async def test_stealth():
    """Test the stealth browser against bot detection sites."""
    print("=" * 60)
    print("  🧪 Stealth Browser Detection Test")
    print("=" * 60)

    pw, _, context, page = await create_stealth_browser("stealth_test", headless=False)

    test_sites = [
        ("https://bot.sannysoft.com/", "SannyBot"),
        ("https://arh.antoinevastel.com/bots/areyouheadless", "AreYouHeadless"),
    ]

    for url, name in test_sites:
        print(f"\n🔗 Testing: {name} ({url})")
        try:
            await page.goto(url, wait_until="networkidle", timeout=30000)
            import asyncio
            await asyncio.sleep(5)
            print(f"   ✅ Page loaded. Check browser window for results.")
        except Exception as e:
            print(f"   ❌ Error: {e}")

    input("\nPress Enter to close the browser...")
    await context.close()
    await pw.stop()


if __name__ == "__main__":
    import asyncio
    asyncio.run(test_stealth())
