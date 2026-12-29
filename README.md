# MyTelegram Android APK Builder

Builds a custom standalone APK from [`loyldg/mytelegram-android`](https://github.com/loyldg/mytelegram-android) in GitHub Actions, patched to connect to your self-hosted [`loyldg/mytelegram`](https://github.com/loyldg/mytelegram) server.

The generated APK uses package ID `org.telegram.messenger.web`, so it installs **side-by-side** with the official Telegram app.

## Usage with GitHub CLI (`gh`)

Trigger a build for your server IP (e.g. local LAN test `192.168.1.17`):

```bash
gh workflow run build-apk.yml \
  -f server_ip=192.168.1.17 \
  -f server_port=20443 \
  -f abi=arm64-v8a \
  -f publish_release=true
```

Watch progress:

```bash
gh run list --workflow=build-apk.yml --limit 5
gh run watch
```

Download the APK from the latest release:

```bash
gh release download --pattern "*.apk"
```

Or rebuild later for a public VPS IP by passing `-f server_ip=YOUR_VPS_IP`.

## Defaults & Notes

- Source: `loyldg/mytelegram-android` (`master`, API Layer 237)
- Toolchain: JDK 17, Android SDK 36, Build-Tools 36.0.0, NDK `27.2.12479018`, CMake `3.22.1`
- Signing: uses `loyldg/mytelegram-android`'s default reproducible-build keystore (for testing only; replace for production distribution)
- RSA key: uses `mytelegram`'s default RSA public key from `ConnectionsManagerEngine.cpp` (if you replace `private.pkcs8.key` on the server, you must also patch the matching public key into the client)
