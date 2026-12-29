# Tommy (MyTelegram Android APK Builder)

Builds the **Tommy** Android APK from [`loyldg/mytelegram-android`](https://github.com/loyldg/mytelegram-android) in GitHub Actions, with:

- App renamed to **Tommy**
- Built-in **Server Settings** button on the first screen (`IntroActivity`), so you can enter/change the MyTelegram server IP and port directly inside the app — **no rebuild needed when your server IP changes!**
- Package ID `org.telegram.messenger.web` (installs side-by-side with official Telegram)

## Usage with GitHub CLI (`gh`)

Trigger a build:

```bash
gh workflow run build-apk.yml \
  -f app_name=Tommy \
  -f server_ip=192.168.1.17 \
  -f server_port=20443 \
  -f abi=arm64-v8a \
  -f publish_release=true
```

Download the latest APK:

```bash
gh release download --pattern "*.apk"
```

## Changing the server without rebuilding
On the app's start screen, tap the **Server: `<ip>:<port>`** pill at the top-left, enter your new IP/hostname and port, and tap **Save**. The app saves it to preferences and reconnects DC 1–3 automatically.
