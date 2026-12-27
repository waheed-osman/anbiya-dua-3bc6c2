#!/usr/bin/env python3
"""Patch the generated android/ folder (idempotent): permissions + foreground service."""
import re

PATH = "android/app/src/main/AndroidManifest.xml"
PERMISSIONS = [
    "android.permission.INTERNET",
    "android.permission.FOREGROUND_SERVICE",
    "android.permission.FOREGROUND_SERVICE_DATA_SYNC",
    "android.permission.POST_NOTIFICATIONS",
    "android.permission.WAKE_LOCK",
    "android.permission.REQUEST_IGNORE_BATTERY_OPTIMIZATIONS",
]
SERVICE = (
    '<service android:name="com.pravera.flutter_foreground_task.service.ForegroundService" '
    'android:foregroundServiceType="dataSync" android:exported="false" />'
)

text = open(PATH, encoding="utf-8").read()

missing = [p for p in PERMISSIONS if p not in text]
if missing:
    tags = "".join('\n    <uses-permission android:name="%s"/>' % p for p in missing)
    text = re.sub(r"(<manifest[^>]*>)", lambda m: m.group(1) + tags, text, count=1)

if "flutter_foreground_task.service.ForegroundService" not in text:
    text = text.replace("</application>", "    " + SERVICE + "\n    </application>", 1)

# السماح باتصالات http:// (مثل OmniRoute محلياً أو على الشبكة) في نسخة release.
if "usesCleartextTraffic" not in text:
    text = re.sub(r"<application\b", '<application android:usesCleartextTraffic="true"', text, count=1)

open(PATH, "w", encoding="utf-8").write(text)
print("AndroidManifest patched")

# توقيع ثابت: يجعل كل نسخة جديدة تُثبَّت فوق القديمة بدون حذف ولا فقدان الإعدادات.
import os

KS = "tool/factory.keystore"
if os.path.exists(KS):
    for name in ("android/app/build.gradle.kts", "android/app/build.gradle"):
        if not os.path.exists(name):
            continue
        g = open(name, encoding="utf-8").read()
        if "factory.keystore" in g:
            break
        if name.endswith(".kts"):
            g += '''
android {
    signingConfigs {
        create("factory") {
            storeFile = file("../../tool/factory.keystore")
            storePassword = "factory123"
            keyAlias = "factory"
            keyPassword = "factory123"
        }
    }
    buildTypes {
        getByName("release") {
            signingConfig = signingConfigs.getByName("factory")
        }
    }
}
'''
        else:
            g += '''
android {
    signingConfigs {
        factory {
            storeFile file("../../tool/factory.keystore")
            storePassword "factory123"
            keyAlias "factory"
            keyPassword "factory123"
        }
    }
    buildTypes {
        release {
            signingConfig signingConfigs.factory
        }
    }
}
'''
        open(name, "w", encoding="utf-8").write(g)
        print("fixed signing key applied to", name)
        break


# تعطيل فحص Lint في بناء الإصدار: ينهار أحياناً داخل الأداة نفسها (LintDriver) ويُسقط البناء رغم سلامة الكود.
for name in ("android/app/build.gradle.kts", "android/app/build.gradle"):
    if not os.path.exists(name):
        continue
    g = open(name, encoding="utf-8").read()
    if "checkReleaseBuilds" in g:
        break
    if name.endswith(".kts"):
        g += '''
android {
    lint {
        checkReleaseBuilds = false
        abortOnError = false
    }
}
'''
    else:
        g += '''
android {
    lint {
        checkReleaseBuilds false
        abortOnError false
    }
}
'''
    open(name, "w", encoding="utf-8").write(g)
    print("lint release checks disabled in", name)
    break
# مزامنة applicationId من tool/app_id.txt تلقائياً (إن وُجد وصحيح) مع إبقاء namespace كما هو.
def _patch_app_id_from_txt():
    if not os.path.exists("tool/app_id.txt"):
        return
    new_id = open("tool/app_id.txt", encoding="utf-8").read().strip()
    if not new_id:
        return
    if not re.match(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$", new_id):
        print("setup_android: invalid tool/app_id.txt, ignored:", new_id)
        return
    if new_id == "com.example" or new_id.startswith("com.example."):
        print("setup_android: warning: tool/app_id.txt starts with com.example. (rejected by Google Play)")
        return
    for name in ("android/app/build.gradle.kts", "android/app/build.gradle"):
        if not os.path.exists(name):
            continue
        g = open(name, encoding="utf-8").read()
        g2 = re.sub(
            r'applicationId(\s*=)?\s*"[^"]*"',
            lambda mm: 'applicationId' + (mm.group(1) or '') + ' "' + new_id + '"',
            g,
            count=1,
        )
        if g2 != g:
            open(name, "w", encoding="utf-8").write(g2)
            print("setup_android: applicationId =", new_id, "in", name)
        break


_patch_app_id_from_txt()
