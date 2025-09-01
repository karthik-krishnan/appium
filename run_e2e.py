#!/usr/bin/env python3
"""
Reference youtube Site :https://www.youtube.com/watch?v=hKHHGZq82Bk
End-to-end runner:
1) Clear validator state (DELETE /state)
2) Launch iOS app via Appium and run test_1 (sets URL, taps two buttons)
3) Fetch /state and print a summary (total / valid / invalid)

Requirements:
  pip install appium-python-client selenium requests
  appium driver install xcuitest
  appium  # running at http://127.0.0.1:4723
"""

import argparse
import time
from dataclasses import dataclass
from typing import Tuple, Optional
import webbrowser

import requests
from appium import webdriver
from appium.options.ios import XCUITestOptions
from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


# -----------------------
# Configuration container
# -----------------------
@dataclass
class Config:
    validator_base: str                         # e.g., http://127.0.0.1:8000
    dest_post_url: str                          # e.g., http://127.0.0.1:8000/
    appium_server: str                          # e.g., http://127.0.0.1:4723
    device_name: str                            # e.g., "iPhone 15"
    platform_version: str                       # e.g., "17.5"
    app_path: str                               # absolute path to Simulator .app
    expected_count: int = 2                     # how many beacons we expect this run
    wait_timeout: int = 30                      # default UI wait timeout (seconds)
    poll_timeout: int = 20                      # how long to poll /state (seconds)
    udid: Optional[str] = None                  # (udid): explicit device/simulator UDID
    bundle_id: Optional[str] = None             # (device): launch installed app by bundleId
    xcode_org_id: Optional[str] = None          # (device): Apple Team ID for WDA signing
    xcode_signing_id: str = "iPhone Developer"  # (device): signing style
    wda_bundle_id: Optional[str] = None         # (device): unique WDA bundle id


# -----------------------
# Validator helpers
# -----------------------
def clear_state(cfg: Config) -> None:
    print("→ Clearing state...", end="", flush=True)
    r = requests.delete(f"{cfg.validator_base}/state", timeout=5)
    r.raise_for_status()
    print("done.")


def fetch_state(cfg: Config) -> dict:
    r = requests.get(f"{cfg.validator_base}/state", timeout=5)
    r.raise_for_status()
    return r.json()


def print_summary(state_json: dict) -> Tuple[int, int, int]:
    records = state_json.get("records", [])
    total = len(records)
    valid = sum(1 for r in records if r.get("ValidationStatus") == "Valid")
    invalid = total - valid
    print("\n===== Validation Summary =====")
    print(f"Total beacons captured : {total}")
    print(f"Valid beacons          : {valid}")
    print(f"Invalid beacons        : {invalid}")
    print("==============================\n")
    return total, valid, invalid


def wait_for_records(cfg: Config, expected: int) -> dict:
    """Poll GET /state until at least `expected` records or timeout."""
    deadline = time.time() + cfg.poll_timeout
    while time.time() < deadline:
        st = fetch_state(cfg)
        if st.get("count", 0) >= expected or len(st.get("records", [])) >= expected:
            return st
        time.sleep(0.75)
    return fetch_state(cfg)


# -----------------------
# Appium driver factory
# -----------------------
def make_driver(cfg: Config) -> webdriver.Remote:
    opts = XCUITestOptions()
    opts.platformName = "iOS"
    opts.automationName = "XCUITest"
    opts.deviceName = cfg.device_name
    opts.platformVersion = cfg.platform_version
    if cfg.udid:
        opts.udid = cfg.udid  
     # Choose how to launch:
    if cfg.bundle_id:
        opts.bundleId = cfg.bundle_id  #app already installed on device
    else:
        opts.app = cfg.app_path        #app for sim / signed .ipa for real device
    opts.noReset = True
    opts.fullReset = False
    opts.autoAcceptAlerts = True      # NEW (device) helps with first-run dialogs

    # Real-device WDA signing (required on devices)
    if cfg.xcode_org_id:              # NEW (device)
        opts.xcodeOrgId = cfg.xcode_org_id   # NEW (device)
    if cfg.xcode_signing_id:          # NEW (device)
        opts.xcodeSigningId = cfg.xcode_signing_id  # NEW (device)
    if cfg.wda_bundle_id:             # NEW (device)
        opts.updatedWDABundleId = cfg.wda_bundle_id # NEW (device)

    # First-time WDA install can be slow
    opts.wdaLaunchTimeout = 120000    # NEW (device)
    opts.wdaConnectionTimeout = 120000# NEW (device)
    # opts.useNewWDA = True          # force reinstall WDA once
    # opts.wdaLocalPort = 8200       # avoid 8100 conflicts
    # opts.showXcodeLog = True 
    return webdriver.Remote(cfg.appium_server, options=opts)


# -----------------------
# NEW (launch): ensure app is foregrounded when using bundleId
# -----------------------
def ensure_app_launched(driver: webdriver.Remote, cfg: Config) -> None:
    if not cfg.bundle_id:
        return  # only relevant when launching by bundleId
    try:
        # 1) Confirm it’s installed
        installed = driver.is_app_installed(cfg.bundle_id)
        if not installed:
            raise RuntimeError(
                f"BundleId {cfg.bundle_id} is not installed on the device. "
                "Install it once from Xcode, or use --app with a signed .ipa."
            )
        # 2) Try to bring it to foreground (preferred high-level API)
        driver.activate_app(cfg.bundle_id)
    except Exception:
        # 3) Fallback to low-level mobile command if activate_app fails
        driver.execute_script("mobile: launchApp", {"bundleId": cfg.bundle_id})

# -----------------------
# Tests (add more here)
# -----------------------
def run_test_1(driver: webdriver.Remote, cfg: Config) -> None:
    print("Running Checkout Scenario...", end="")
    """
    Test 1: set URL and tap two buttons.
    NOTE: Accessibility identifiers are local to this test, so future tests
    can use different views/IDs without interference.
    """
    # Accessibility IDs (scoped to this test)
    ID_URL   = "urlTextField"
    ID_SENDA = "sendAButton"
    ID_SENDB = "sendBButton"
    ID_LAST  = "lastResponseText"

    wait = WebDriverWait(driver, cfg.wait_timeout)

    # 1) Set the URL field
    url_field = _find_first(
        wait,
        (AppiumBy.ACCESSIBILITY_ID, ID_URL),
        (AppiumBy.IOS_PREDICATE, "type == 'XCUIElementTypeTextField'")
    )
    url_field.clear()
    url_field.send_keys(cfg.dest_post_url)

    # 2) Tap Send A
    send_a = _find_first(
        wait,
        (AppiumBy.ACCESSIBILITY_ID, ID_SENDA),
        (AppiumBy.IOS_PREDICATE, "name BEGINSWITH 'Send A'")
    )
    send_a.click()
    
    # 3) Optional: confirm response text appears
    _wait_response_text(wait, ID_LAST)

    # 4) Tap Send B
    send_b = _find_first(
        wait,
        (AppiumBy.ACCESSIBILITY_ID, ID_SENDB),
        (AppiumBy.IOS_PREDICATE, "name BEGINSWITH 'Send B'")
    )
    send_b.click()

    # 5) Optional: small pause to let the second request complete
    time.sleep(1.0)
    print("done.")


# Helper: find by primary locator, else fallback
def _find_first(wait: WebDriverWait, primary, fallback) -> object:
    try:
        return wait.until(EC.presence_of_element_located(primary))
    except Exception:
        return wait.until(EC.presence_of_element_located(fallback))


def _wait_response_text(wait: WebDriverWait, resp_id: str) -> None:
    try:
        wait.until(lambda d: "Status:" in d.find_element(AppiumBy.ACCESSIBILITY_ID, resp_id).text)
    except Exception:
        # If the label/ID isn't present, continue anyway
        pass


# -----------------------
# Main
# -----------------------
def parse_args() -> Config:
    p = argparse.ArgumentParser()
    p.add_argument("--validator", default="http://192.168.86.62:8000", help="Validator base URL")
    p.add_argument("--dest", default="http://192.168.86.62:8000/", help="Destination URL the app should POST to")
    p.add_argument("--server", default="http://127.0.0.1:4723", help="Appium server URL")
    p.add_argument("--device", default="iPhone 16 Pro", help="Simulator device name")
    p.add_argument("--platform", default="18.3", help="Simulator iOS version")
    # p.add_argument("--app", required=True, help="Absolute path to Simulator .app")
    p.add_argument("--expected", type=int, default=2, help="Expected number of beacons")
    p.add_argument("--ui-timeout", type=int, default=30, help="UI wait timeout (seconds)")
    p.add_argument("--poll-timeout", type=int, default=20, help="State polling timeout (seconds)")    

    app_group = p.add_mutually_exclusive_group(required=False)                 # NEW
    app_group.add_argument("--app", default=None,                              # NEW
                           help=".app (sim) or signed .ipa (device)")         # NEW
    app_group.add_argument("--bundle-id", default=None,                        # NEW
                           help="Bundle ID if app is already installed")       # NEW

    p.add_argument("--udid", default=None, help="Device/Simulator UDID (optional)")
    # p.add_argument("--bundle-id", default=None, help="Bundle ID if app is already installed (device)")
    p.add_argument("--xcode-org-id", default=None, help="Apple Team ID for WDA signing")                
    p.add_argument("--xcode-signing-id", default="iPhone Developer", help="Signing style")              
    p.add_argument("--wda-bundle-id", default=None, help="Updated WDA bundle id (unique)")              
      
    args = p.parse_args()

    return Config(
        app_path=args.app or "",                                              # NEW (avoid None)
        bundle_id=args.bundle_id,         
        validator_base=args.validator,
        dest_post_url=args.dest,
        appium_server=args.server,
        device_name=args.device,
        platform_version=args.platform,
        # app_path=args.app,
        expected_count=args.expected,
        wait_timeout=args.ui_timeout,
        poll_timeout=args.poll_timeout,
        udid=args.udid,
        # bundle_id=args.bundle_id,              
        xcode_org_id=args.xcode_org_id,        
        xcode_signing_id=args.xcode_signing_id,
        wda_bundle_id=args.wda_bundle_id
    )


def main() -> None:
    cfg = parse_args()

    # 1) Clear validator state
    clear_state(cfg)

    # 2) Launch app and run test(s)
    driver: Optional[webdriver.Remote] = None
    try:
        driver = make_driver(cfg)
        ensure_app_launched(driver, cfg)      # (launch): bring app to foreground
        run_test_1(driver, cfg)   # ← add more: run_test_2(driver, cfg), etc.
        run_test_1(driver, cfg)   # ← add more: run_test_2(driver, cfg), etc.
    finally:
        if driver:
            driver.quit()

    # 3) Fetch and print summary
    st = wait_for_records(cfg, expected=cfg.expected_count)
    print_summary(st)
    try:
        webbrowser.open(f"{cfg.validator_base}/state/html", new=2)  # new=2 → new tab if possible
    except Exception as e:
            print(f"Could not open browser automatically: {e}\nOpen manually: {cfg.validator_base}/state/html")

if __name__ == "__main__":
    main()
