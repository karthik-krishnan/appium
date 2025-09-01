from appium import webdriver
from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from appium.options.ios import XCUITestOptions

APP_PATH = "/Users/Karthik.Krishnan/Library/Developer/Xcode/DerivedData/Simple_Beacon_Sender-epqclfbdsusjonaojilkubxmacyv/Build/Products/Debug-iphonesimulator/Simple Beacon Sender.app"
SERVER = "http://127.0.0.1:4723"

opts = XCUITestOptions()
opts.platformName = "iOS"
opts.automationName = "XCUITest"
opts.deviceName = "iPhone 16 Pro"       # match an installed Simulator
opts.platformVersion = "18.3"       # match your Simulator’s iOS version
opts.udid = "93518FFD-C7C0-4A7D-ACA2-1D31D6E20978"
opts.app = APP_PATH
opts.noReset = True

driver = webdriver.Remote(SERVER, options=opts)
wait = WebDriverWait(driver, 20)

try:
    # Set URL
    url = wait.until(EC.presence_of_element_located((AppiumBy.ACCESSIBILITY_ID, "urlTextField")))
    url.clear()
    url.send_keys("http://192.168.86.62:8000")  # your server

    # Tap Send A
    btnA = wait.until(EC.element_to_be_clickable((AppiumBy.ACCESSIBILITY_ID, "sendAButton")))
    btnA.click()

    # Wait for response text to include "Status:"
    def has_status(d):
        t = d.find_element(AppiumBy.ACCESSIBILITY_ID, "lastResponseText").text
        return "Status:" in t
    wait.until(has_status)

    # Tap Send B
    btnB = wait.until(EC.element_to_be_clickable((AppiumBy.ACCESSIBILITY_ID, "sendBButton")))
    btnB.click()
    wait.until(has_status)

finally:
    driver.quit()
