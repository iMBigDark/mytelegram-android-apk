#!/usr/bin/env python3
"""Patch loyldg/mytelegram-android for Tommy:
1. Replace default server IP (192.168.1.100) and port (20443) with configured defaults.
2. Rename app to APP_NAME (default: Tommy).
3. Add a runtime Server IP/Port picker button at the top-left of IntroActivity
   so users can change servers without rebuilding the APK.
4. Apply the saved custom server IP/port in ConnectionsManager.init().
5. Apply optional ABI filter, disable heavy native debug symbols, and keep JVM heap safe.
"""

import os
import pathlib
import re
import sys


def require_replace(text: str, old: str, new: str, label: str) -> str:
    if old not in text:
        raise SystemExit(f"PATCH FAILED: could not find anchor for {label}")
    if text.count(old) != 1:
        raise SystemExit(f"PATCH FAILED: anchor for {label} matched {text.count(old)} times (expected 1)")
    return text.replace(old, new, 1)


def main() -> None:
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "Telegram")
    server_ip = os.environ["SERVER_IP"].strip()
    server_port = os.environ["SERVER_PORT"].strip()
    app_name = os.environ.get("APP_NAME", "Tommy").strip() or "Tommy"
    target_abi = os.environ.get("TARGET_ABI", "arm64-v8a").strip()

    if not re.fullmatch(r"[0-9A-Za-z.\-:]+", server_ip):
        raise SystemExit(f"Invalid server_ip: {server_ip}")
    if not re.fullmatch(r"\d+", server_port) or not (1 <= int(server_port) <= 65535):
        raise SystemExit(f"Invalid server_port: {server_port}")
    app_name_xml = app_name.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    # 1. Replace default MyTelegram server IP (192.168.1.100)
    changed = []
    for p in root.rglob("*"):
        if not p.is_file() or ".git" in p.parts:
            continue
        try:
            raw = p.read_bytes()
        except OSError:
            continue
        if b"192.168.1.100" not in raw or b"\x00" in raw:
            continue
        text = raw.decode("utf-8", errors="ignore")
        count = text.count("192.168.1.100")
        if count:
            p.write_text(text.replace("192.168.1.100", server_ip), encoding="utf-8")
            changed.append((str(p), count))
    if not changed:
        raise SystemExit("Did not find 192.168.1.100 anywhere in the cloned repo!")
    print("Replaced 192.168.1.100 with", server_ip, "in:", changed)

    # 2. Update default DC1 port in ConnectionsManager.cpp if custom
    cm_cpp = root / "TMessagesProj/jni/tgnet/ConnectionsManager.cpp"
    if cm_cpp.exists() and server_port != "20443":
        text = cm_cpp.read_text(encoding="utf-8")
        new_text, n1 = re.subn(r"uint32_t\s+port\s*=\s*20443\s*;", f"uint32_t port={server_port};", text)
        new_text, n2 = re.subn(r"uint32_t\s+port2\s*=\s*20443\s*;", f"uint32_t port2={server_port};", new_text)
        if n1 == 0:
            raise SystemExit("Could not find port=20443 in ConnectionsManager.cpp")
        cm_cpp.write_text(new_text, encoding="utf-8")
        print(f"Updated port to {server_port} (port={n1}, port2={n2})")

    # 3. Rename app to Tommy (or custom app_name) in strings.xml
    strings_xml = root / "TMessagesProj/src/main/res/values/strings.xml"
    text = strings_xml.read_text(encoding="utf-8")
    text = require_replace(
        text,
        '<string name="AppName">Telegram</string>',
        f'<string name="AppName">{app_name_xml}</string>',
        "strings.xml AppName",
    )
    text = require_replace(
        text,
        '<string name="AppNameBeta">Telegram Beta</string>',
        f'<string name="AppNameBeta">{app_name_xml} Beta</string>',
        "strings.xml AppNameBeta",
    )
    text = require_replace(
        text,
        '<string name="Page1Title">Telegram</string>',
        f'<string name="Page1Title">{app_name_xml}</string>',
        "strings.xml Page1Title",
    )
    strings_xml.write_text(text, encoding="utf-8")
    print(f"Renamed app strings to '{app_name}'")

    # 4. Re-apply saved runtime server IP/port in ConnectionsManager.init()
    cm_java = root / "TMessagesProj/src/main/java/org/telegram/tgnet/ConnectionsManager.java"
    text = cm_java.read_text(encoding="utf-8")
    init_anchor = (
        "        native_init(currentAccount, version, layer, apiId, deviceModel, systemVersion, "
        "appVersion, langCode, systemLangCode, configPath, logPath, regId, cFingerprint, installer, "
        "packageId, timezoneOffset, userId, userPremium, enablePushConnection, "
        "ApplicationLoader.isNetworkOnline(), ApplicationLoader.getCurrentNetworkType(), "
        "SharedConfig.measureDevicePerformanceClass());\n"
        "        checkConnection();"
    )
    init_patch = (
        init_anchor
        + "\n"
        + "        String tommyServerIp = preferences.getString(\"tommy_server_ip\", null);\n"
        + "        int tommyServerPort = preferences.getInt(\"tommy_server_port\", "
        + server_port
        + ");\n"
        + "        if (tommyServerIp != null && !tommyServerIp.trim().isEmpty() && tommyServerPort > 0 && tommyServerPort <= 65535) {\n"
        + "            String trimmedIp = tommyServerIp.trim();\n"
        + "            applyDatacenterAddress(1, trimmedIp, tommyServerPort);\n"
        + "            applyDatacenterAddress(2, trimmedIp, tommyServerPort);\n"
        + "            applyDatacenterAddress(3, trimmedIp, tommyServerPort);\n"
        + "        }"
    )
    text = require_replace(text, init_anchor, init_patch, "ConnectionsManager.init")
    cm_java.write_text(text, encoding="utf-8")
    print("Patched ConnectionsManager.java to apply saved server address on startup")

    # 5. Add Server IP/Port picker button on IntroActivity
    intro_java = root / "TMessagesProj/src/main/java/org/telegram/ui/IntroActivity.java"
    text = intro_java.read_text(encoding="utf-8")

    # 5a. Imports
    text = require_replace(
        text,
        "import android.widget.TextView;",
        "import android.text.InputType;\n"
        "import android.widget.EditText;\n"
        "import android.widget.LinearLayout;\n"
        "import android.widget.TextView;\n"
        "import android.widget.Toast;",
        "IntroActivity imports",
    )

    # 5b. Field
    text = require_replace(
        text,
        "    private TextView startMessagingButton;",
        "    private TextView startMessagingButton;\n"
        "    private TextView tommyServerButton;",
        "IntroActivity field",
    )

    # 5c. Keep topMargin aligned with themeFrameLayout in custom onLayout
    text = require_replace(
        text,
        "                if (marginLayoutParams.topMargin != newTopMargin) {\n"
        "                    marginLayoutParams.topMargin = newTopMargin;\n"
        "                    themeFrameLayout.requestLayout();\n"
        "                }",
        "                if (marginLayoutParams.topMargin != newTopMargin) {\n"
        "                    marginLayoutParams.topMargin = newTopMargin;\n"
        "                    themeFrameLayout.requestLayout();\n"
        "                }\n"
        "                if (tommyServerButton != null) {\n"
        "                    MarginLayoutParams serverLp = (MarginLayoutParams) tommyServerButton.getLayoutParams();\n"
        "                    int serverTopMargin = newTopMargin + dp(12);\n"
        "                    if (serverLp.topMargin != serverTopMargin) {\n"
        "                        serverLp.topMargin = serverTopMargin;\n"
        "                        tommyServerButton.requestLayout();\n"
        "                    }\n"
        "                }",
        "IntroActivity onLayout",
    )

    # 5d. Create button & dialog
    safe_ip_java = server_ip.replace("\\", "\\\\").replace('"', '\\"')
    button_code = f"""        frameContainerView.addView(themeFrameLayout, LayoutHelper.createFrame(64, 64, Gravity.TOP | Gravity.RIGHT, 0, themeMargin, themeMargin, 0));

        tommyServerButton = new TextView(context);
        tommyServerButton.setGravity(Gravity.CENTER);
        tommyServerButton.setSingleLine(true);
        tommyServerButton.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 13);
        tommyServerButton.setTypeface(AndroidUtilities.bold());
        tommyServerButton.setPadding(dp(14), dp(6), dp(14), dp(6));
        SharedPreferences tommyPrefs = ApplicationLoader.applicationContext.getSharedPreferences("mainconfig", Activity.MODE_PRIVATE);
        String initialServerIp = tommyPrefs.getString("tommy_server_ip", "{safe_ip_java}");
        int initialServerPort = tommyPrefs.getInt("tommy_server_port", {server_port});
        tommyServerButton.setText("Server: " + initialServerIp + ":" + initialServerPort);
        tommyServerButton.setOnClickListener(v -> showTommyServerDialog(v.getContext()));
        frameContainerView.addView(tommyServerButton, LayoutHelper.createFrame(LayoutHelper.WRAP_CONTENT, 36, Gravity.TOP | Gravity.LEFT, 16, themeMargin + 12, 80, 0));"""

    text = require_replace(
        text,
        "        frameContainerView.addView(themeFrameLayout, LayoutHelper.createFrame(64, 64, Gravity.TOP | Gravity.RIGHT, 0, themeMargin, themeMargin, 0));",
        button_code,
        "IntroActivity createView button",
    )

    # 5e. Update colors for light/dark theme (initial + animated transition)
    text = require_replace(
        text,
        "        switchLanguageTextView.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlueText4));\n"
        "        startMessagingButton.setTextColor(Theme.getColor(Theme.key_featuredStickers_buttonText));",
        "        switchLanguageTextView.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlueText4));\n"
        "        updateTommyServerButtonStyle();\n"
        "        startMessagingButton.setTextColor(Theme.getColor(Theme.key_featuredStickers_buttonText));",
        "IntroActivity updateColors initial",
    )
    text = require_replace(
        text,
        "            if (switchLanguageTextView != null) {\n"
        "                switchLanguageTextView.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlueText4));\n"
        "            }",
        "            if (switchLanguageTextView != null) {\n"
        "                switchLanguageTextView.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlueText4));\n"
        "            }\n"
        "            updateTommyServerButtonStyle();",
        "IntroActivity updateColors animated",
    )

    # 5f. Add theme helper and dialog helper right before class closing brace
    dialog_method = f"""
    private void updateTommyServerButtonStyle() {{
        if (tommyServerButton == null) {{
            return;
        }}
        int accentColor = Theme.getColor(Theme.key_windowBackgroundWhiteBlueText4);
        tommyServerButton.setTextColor(accentColor);
        GradientDrawable pill = new GradientDrawable();
        pill.setCornerRadius(dp(18));
        pill.setColor(ColorUtils.setAlphaComponent(accentColor, 26));
        pill.setStroke(dp(1), ColorUtils.setAlphaComponent(accentColor, 90));
        tommyServerButton.setBackground(pill);
    }}

    private void showTommyServerDialog(Context context) {{
        SharedPreferences prefs = ApplicationLoader.applicationContext.getSharedPreferences("mainconfig", Activity.MODE_PRIVATE);
        String currentIp = prefs.getString("tommy_server_ip", "{safe_ip_java}");
        int currentPort = prefs.getInt("tommy_server_port", {server_port});

        LinearLayout container = new LinearLayout(context);
        container.setOrientation(LinearLayout.VERTICAL);
        container.setPadding(dp(24), dp(12), dp(24), dp(4));

        TextView ipLabel = new TextView(context);
        ipLabel.setText("Server IP or Hostname");
        ipLabel.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 13);
        ipLabel.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteGrayText));
        container.addView(ipLabel);

        EditText ipInput = new EditText(context);
        ipInput.setSingleLine(true);
        ipInput.setHint("{safe_ip_java}");
        ipInput.setText(currentIp);
        ipInput.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText));
        ipInput.setHintTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteHintText));
        ipInput.setSelection(ipInput.getText().length());
        container.addView(ipInput, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT, 0, 4, 0, 12));

        TextView portLabel = new TextView(context);
        portLabel.setText("Port");
        portLabel.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 13);
        portLabel.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteGrayText));
        container.addView(portLabel);

        EditText portInput = new EditText(context);
        portInput.setSingleLine(true);
        portInput.setInputType(InputType.TYPE_CLASS_NUMBER);
        portInput.setHint("{server_port}");
        portInput.setText(String.valueOf(currentPort));
        portInput.setTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteBlackText));
        portInput.setHintTextColor(Theme.getColor(Theme.key_windowBackgroundWhiteHintText));
        container.addView(portInput, LayoutHelper.createLinear(LayoutHelper.MATCH_PARENT, LayoutHelper.WRAP_CONTENT, 0, 4, 0, 4));

        AlertDialog.Builder builder = new AlertDialog.Builder(context);
        builder.setTitle("Server Settings");
        builder.setView(container);
        builder.setPositiveButton("Save", (dialog, which) -> {{
            String newIp = ipInput.getText().toString().trim();
            String portStr = portInput.getText().toString().trim();
            int newPort;
            try {{
                newPort = Integer.parseInt(portStr);
            }} catch (NumberFormatException e) {{
                Toast.makeText(context, "Invalid port number", Toast.LENGTH_SHORT).show();
                return;
            }}
            if (newIp.isEmpty()) {{
                Toast.makeText(context, "Server IP cannot be empty", Toast.LENGTH_SHORT).show();
                return;
            }}
            if (newPort < 1 || newPort > 65535) {{
                Toast.makeText(context, "Port must be between 1 and 65535", Toast.LENGTH_SHORT).show();
                return;
            }}
            prefs.edit()
                    .putString("tommy_server_ip", newIp)
                    .putInt("tommy_server_port", newPort)
                    .apply();
            for (int a = 0; a < UserConfig.MAX_ACCOUNT_COUNT; a++) {{
                ConnectionsManager cm = ConnectionsManager.getInstance(a);
                if (!UserConfig.getInstance(a).isClientActivated()) {{
                    cm.cleanup(true);
                }}
                cm.applyDatacenterAddress(1, newIp, newPort);
                cm.applyDatacenterAddress(2, newIp, newPort);
                cm.applyDatacenterAddress(3, newIp, newPort);
                cm.checkConnection();
            }}
            if (tommyServerButton != null) {{
                tommyServerButton.setText("Server: " + newIp + ":" + newPort);
            }}
            Toast.makeText(context, "Server set to " + newIp + ":" + newPort, Toast.LENGTH_SHORT).show();
        }});
        builder.setNegativeButton("Cancel", null);
        showDialog(builder.create());
    }}
}}
"""
    last_brace = text.rfind("}")
    if last_brace == -1:
        raise SystemExit("Could not find closing brace in IntroActivity.java")
    text = text[:last_brace] + dialog_method
    intro_java.write_text(text, encoding="utf-8")
    print("Patched IntroActivity.java with runtime Server Settings picker")

    # 6. Narrow ABI filter and disable heavy native debug symbols for faster builds
    app_gradle = root / "TMessagesProj_AppStandalone/build.gradle"
    text = app_gradle.read_text(encoding="utf-8")
    if target_abi != "all":
        new_text, n = re.subn(
            r'abiFilters\s+"armeabi-v7a",\s*"arm64-v8a",\s*"x86",\s*"x86_64"',
            f'abiFilters "{target_abi}"',
            text,
        )
        if n == 0:
            raise SystemExit("Could not update abiFilters in TMessagesProj_AppStandalone/build.gradle")
        text = new_text
        print(f"Set abiFilters to {target_abi} ({n} replacement)")
    text = text.replace("ndk.debugSymbolLevel = 'FULL'", "ndk.debugSymbolLevel = 'NONE'")
    app_gradle.write_text(text, encoding="utf-8")

    # 7. Keep JVM heap safe on 16GB GitHub runners alongside parallel C++ builds
    gp = root / "gradle.properties"
    text = gp.read_text(encoding="utf-8")
    text = text.replace("org.gradle.jvmargs=-Xmx8g", "org.gradle.jvmargs=-Xmx6g")
    text = text.replace("org.gradle.daemon=true", "org.gradle.daemon=false")
    gp.write_text(text, encoding="utf-8")
    print("All Tommy patches applied successfully!")


if __name__ == "__main__":
    main()
