#!/usr/bin/env python3
"""
One-flow E2E runner (single session):
1) DELETE /state
2) POST /sessions
3) POST /flows ("login","Login") -> run_test_1() -> POST /flows/end
4) POST /sessions/end
5) Print summary, open dashboard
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
    validator_base: str
    dest_post_url: str
    appium_server: str
    device_name: str
    platform_version: str
    app_path: str
    expected_count: int = 2
    wait_timeout: int = 30
    poll_timeout: int = 20
    udid: Optional[str] = None
    bundle_id: Optional[str] = None
    xcode_org_id: Optional[str] = None
    xcode_signing_id: str = "iPhone Developer"
    wda_bundle_id: Optional[str] = None
    # (no flow fields; we pass at call site)  # NEW


# -----------------------
# Validator helpers
# -----------------------
def clear_state(cfg: Config) -> None:
    print("→ Clearing state...", end="", flush=True)
    r = requests.delete(f"{cfg.validator_base}/state", timeout=5)
    r.raise_for_status()
    print("done.")


def start_session(cfg: Config) -> str:
    print("→ Starting session...", end="", flush=True)
    r = requests.post(f"{cfg.validator_base}/sessions", timeout=5)
    r.raise_for_status()
    sid = r.json().get("sessionId")
    print(f" {sid}\n")
    return sid or ""


def end_session(cfg: Config) -> None:
    print("→ Ending session...", end="", flush=True)
    r = requests.post(f"{cfg.validator_base}/sessions/end", timeout=5)
    if r.status_code not in (200, 409):  # 409 = no active session
        r.raise_for_status()
    print("done.")


def start_flow(cfg: Config, flow_id: str, flow_name: Optional[str] = None) -> None:  # NEW
    print(f"→ Starting flow '{flow_id}'...", end="", flush=True)
    body = {"flowId": flow_id}
    if flow_name:
        body["name"] = flow_name
    r = requests.post(f"{cfg.validator_base}/flows", json=body, timeout=5)
    r.raise_for_status()
    print("done.")


def end_flow(cfg: Config) -> None:
    print("→ Ending flow...", end="", flush=True)
    r = requests.post(f"{cfg.validator_base}/flows/end", timeout=5)
    if r.status_code not in (200, 409):  # 409 = no active flow
        r.raise_for_status()
    print("done.\n")


def fetch_state(cfg: Config) -> dict:
    r = requests.get(f"{cfg.validator_base}/state", timeout=5)
    r.raise_for_status()
    return r.json()


def print_summary(state_json: dict) -> Tuple[int, int, int]:
    records = state_json.get("records", [])
    count_summary = state_json["summary"]
    totalCount = count_summary["messageCount"]
    validCount = count_summary["validCount"]
    invalidCount = count_summary["invalidCount"]
    sessionCount = count_summary["sessionCount"]
    flowCount = count_summary["flowCount"]
    print("\n===== Validation Summary =====")
    print(f"Total events   : {totalCount}")
    print(f"Valid events   : {validCount}")
    print(f"Invalid events : {invalidCount}")
    print(f"Total sessions : {sessionCount}")
    print(f"Total flows    : {flowCount}")
    print("==============================\n")


def wait_for_records(cfg: Config, expected: int) -> dict:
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
    if cfg.bundle_id:
        opts.bundleId = cfg.bundle_id  # launch installed app
    else:
        opts.app = cfg.app_path        # .app (sim) or signed .ipa (device)
    opts.noReset = True
    opts.fullReset = False
    opts.autoAcceptAlerts = True

    if cfg.xcode_org_id:
        opts.xcodeOrgId = cfg.xcode_org_id
    if cfg.xcode_signing_id:
        opts.xcodeSigningId = cfg.xcode_signing_id
    if cfg.wda_bundle_id:
        opts.updatedWDABundleId = cfg.wda_bundle_id

    opts.wdaLaunchTimeout = 120000
    opts.wdaConnectionTimeout = 120000
    return webdriver.Remote(cfg.appium_server, options=opts)


def ensure_app_launched(driver: webdriver.Remote, cfg: Config) -> None:
    if not cfg.bundle_id:
        return
    try:
        installed = driver.is_app_installed(cfg.bundle_id)
        if not installed:
            raise RuntimeError(
                f"BundleId {cfg.bundle_id} is not installed on the device. "
                "Install it once from Xcode, or use --app with a signed .ipa."
            )
        driver.activate_app(cfg.bundle_id)
    except Exception:
        driver.execute_script("mobile: launchApp", {"bundleId": cfg.bundle_id})


# -----------------------
# Test(s)
# -----------------------
def run_test_1(driver: webdriver.Remote, cfg: Config) -> None:
    print("→ Running Login Scenario...", end="")
    ID_URL   = "urlTextField"
    ID_SENDA = "sendAButton"
    ID_SENDB = "sendBButton"
    ID_LAST  = "lastResponseText"

    wait = WebDriverWait(driver, cfg.wait_timeout)

    # Set destination URL
    url_field = _find_first(
        wait,
        (AppiumBy.ACCESSIBILITY_ID, ID_URL),
        (AppiumBy.IOS_PREDICATE, "type == 'XCUIElementTypeTextField'")
    )
    url_field.clear()
    url_field.send_keys(cfg.dest_post_url)

    # Send A
    send_a = _find_first(
        wait,
        (AppiumBy.ACCESSIBILITY_ID, ID_SENDA),
        (AppiumBy.IOS_PREDICATE, "name BEGINSWITH 'Send A'")
    )
    send_a.click()

    _wait_response_text(wait, ID_LAST)

    # Send B
    send_b = _find_first(
        wait,
        (AppiumBy.ACCESSIBILITY_ID, ID_SENDB),
        (AppiumBy.IOS_PREDICATE, "name BEGINSWITH 'Send B'")
    )
    send_b.click()

    time.sleep(1.0)
    print("done.")


def _find_first(wait: WebDriverWait, primary, fallback) -> object:
    try:
        return wait.until(EC.presence_of_element_located(primary))
    except Exception:
        return wait.until(EC.presence_of_element_located(fallback))


def _wait_response_text(wait: WebDriverWait, resp_id: str) -> None:
    try:
        wait.until(EC.any_of(
            EC.text_to_be_present_in_element((AppiumBy.ACCESSIBILITY_ID, resp_id), "Status:"),
            EC.text_to_be_present_in_element((AppiumBy.ACCESSIBILITY_ID, resp_id), "Error")
        ))
    except Exception:
        pass


# -----------------------
# Main
# -----------------------
def parse_args() -> Config:
    p = argparse.ArgumentParser()
    p.add_argument("--validator", default="http://192.168.86.62:8000", help="Validator base URL")
    p.add_argument("--dest", default="http://192.168.86.62:8000/", help="Destination URL the app should POST to")
    p.add_argument("--server", default="http://127.0.0.1:4723", help="Appium server URL")
    p.add_argument("--device", default="iPhone 16 Pro", help="Simulator/device name")
    p.add_argument("--platform", default="18.3", help="iOS version")
    p.add_argument("--expected", type=int, default=2, help="Expected number of beacons")
    p.add_argument("--ui-timeout", type=int, default=30, help="UI wait timeout (seconds)")
    p.add_argument("--poll-timeout", type=int, default=20, help="State polling timeout (seconds)")

    app_group = p.add_mutually_exclusive_group(required=False)
    app_group.add_argument("--app", default=None, help=".app (sim) or signed .ipa (device)")
    app_group.add_argument("--bundle-id", default=None, help="Bundle ID if app is already installed")

    p.add_argument("--udid", default=None, help="Device/Simulator UDID (optional)")
    p.add_argument("--xcode-org-id", default=None, help="Apple Team ID for WDA signing")
    p.add_argument("--xcode-signing-id", default="iPhone Developer", help="Signing style")
    p.add_argument("--wda-bundle-id", default=None, help="Updated WDA bundle id (unique)")

    args = p.parse_args()

    return Config(
        app_path=args.app or "",
        bundle_id=args.bundle_id,
        validator_base=args.validator,
        dest_post_url=args.dest,
        appium_server=args.server,
        device_name=args.device,
        platform_version=args.platform,
        expected_count=args.expected,
        wait_timeout=args.ui_timeout,
        poll_timeout=args.poll_timeout,
        udid=args.udid,
        xcode_org_id=args.xcode_org_id,
        xcode_signing_id=args.xcode_signing_id,
        wda_bundle_id=args.wda_bundle_id,
    )


def main() -> None:
    cfg = parse_args()

    # 1) Clear validator state
    clear_state(cfg)

    # 2) Start session & flow (use parameterized function)  # CHANGED
    start_session(cfg)
    
    # 3) Launch app and run test(s)
    driver: Optional[webdriver.Remote] = None
    try:
        driver = make_driver(cfg)
        ensure_app_launched(driver, cfg)
        start_flow(cfg, "login", "Login")
        run_test_1(driver, cfg)
        end_flow(cfg)
        start_flow(cfg, "loyal_customer_login", "Loyal Customer Login")
        run_test_1(driver, cfg)
        end_flow(cfg)
    finally:
        if driver:
            driver.update_settings({"autoCorrection": True})
            driver.quit()

    # 4) End session
    end_session(cfg)

    # 5) Fetch and print summary
    st = wait_for_records(cfg, expected=cfg.expected_count)
    print_summary(st)

    # 6) Open dashboard
    try:
        webbrowser.open(f"{cfg.validator_base}/dashboard/html", new=2)
    except Exception as e:
        print(f"Could not open browser automatically: {e}\nOpen manually: {cfg.validator_base}/dashboard/html")


if __name__ == "__main__":
    main()
