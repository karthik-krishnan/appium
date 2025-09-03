SIMULATOR_APP_PATH="/Users/Karthik.Krishnan/Library/Developer/Xcode/DerivedData/Simple_Beacon_Sender-epqclfbdsusjonaojilkubxmacyv/Build/Products/Debug-iphonesimulator/Simple Beacon Sender.app"
DEVICE_APP_PATH="/Users/Karthik.Krishnan/Library/Developer/Xcode/DerivedData/Simple_Beacon_Sender-epqclfbdsusjonaojilkubxmacyv/Build/Products/Debug-iphoneos/Simple Beacon Sender.app"
SIMULATOR_UDID="93518FFD-C7C0-4A7D-ACA2-1D31D6E20978"
DEVICE_UDID="00008130-00092C583E90001C"

python3 run_e2e_new.py \
  --device "iPhone 16 Pro" \
  --platform 18.3 \
  --udid $DEVICE_UDID \
  --xcode-org-id P245QW27WQ \
  --wda-bundle-id com.yourco.WebDriverAgentRunner \
  --dest http://192.168.86.62:2000/ \
  --bundle-id in.karthiks.Simple-Beacon-Sender
  # --app "$DEVICE_APP_PATH"
