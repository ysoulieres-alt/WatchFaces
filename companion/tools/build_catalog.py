#!/usr/bin/env python3
"""Build Watch Face Push payload APKs & catalog metadata from faces/*/.

Discovers every watch face under `<repo>/faces/<slug>/` containing
`AndroidManifest.xml` and `res/raw/watchface.xml`, reads optional `face.json`
for store pricing/Play Billing product metadata, repackages each with the
Watch Face Push package naming rule:

    <HUB_PACKAGE>.watchfacepush.<face_id>

Validates each APK with Google's `validator-push-cli` to obtain its official
validation token, and writes:
  - companion/phone/src/main/assets/catalog/catalog.json
  - companion/phone/src/main/assets/catalog/<slug>.apk
  - companion/phone/src/main/assets/catalog/preview_<slug>.png
  - companion/wear/src/main/assets/default_watchface.apk
  - companion/wear/src/main/res/values/wfp_default.xml
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ANDROID_NS = "{http://schemas.android.com/apk/res/android}"
HUB_PACKAGE = os.environ.get("HUB_PACKAGE", "com.ysoulieres.watchfacerpro")
DEFAULT_FACE = os.environ.get("DEFAULT_FACE", "starter-classic")
VALIDATOR_VERSION = "1.1.0-alpha01"

COMPANION_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = COMPANION_ROOT.parent
FACES_DIR = REPO_ROOT / "faces"

PHONE_CATALOG_DIR = COMPANION_ROOT / "phone" / "src" / "main" / "assets" / "catalog"
WEAR_ASSETS_DIR = COMPANION_ROOT / "wear" / "src" / "main" / "assets"
WEAR_VALUES_DIR = COMPANION_ROOT / "wear" / "src" / "main" / "res" / "values"


def find_sdk_tool(name: str, sdk_dir: Path) -> str:
    found = shutil.which(name)
    if found:
        return found
    candidate = sdk_dir / "build-tools" / "36.0.0" / name
    if candidate.is_file():
        return str(candidate)
    raise FileNotFoundError(f"Could not find required Android SDK tool: {name}")


def find_validator_jar() -> Path:
    tools_dir = Path(os.environ.get("WFF_TOOLS_DIR", Path.home() / ".local" / "share" / "wff-tools"))
    jar = tools_dir / f"validator-push-cli-{VALIDATOR_VERSION}.jar"
    if not jar.is_file():
        raise FileNotFoundError(
            f"Missing {jar}. Run `bash scripts/setup-env.sh` from the repo root first."
        )
    return jar


def load_signing_config() -> tuple[str, str, str, str]:
    """Return (keystore, alias, store_pass, key_pass), preferring upload key."""
    env_file = Path(os.environ.get("KEY_ENV", Path.home() / ".android" / "aviator1-upload.env"))
    env_vars = dict(os.environ)
    if env_file.is_file() and not env_vars.get("UPLOAD_KEYSTORE"):
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env_vars[k.strip()] = v.strip().strip('"').strip("'")

    ks = env_vars.get("UPLOAD_KEYSTORE", "")
    if ks and Path(ks).is_file():
        return (
            ks,
            env_vars["UPLOAD_KEY_ALIAS"],
            env_vars["UPLOAD_STORE_PASS"],
            env_vars["UPLOAD_KEY_PASS"],
        )

    debug_ks = str(Path.home() / ".android" / "debug.keystore")
    if not Path(debug_ks).is_file():
        raise FileNotFoundError(f"Neither upload keystore nor debug keystore found ({debug_ks})")
    print("[warn] Using debug.keystore to sign Watch Face Push payload APK(s).")
    return (debug_ks, "androiddebugkey", "android", "android")


def read_strings(strings_xml: Path) -> dict[str, str]:
    if not strings_xml.is_file():
        return {}
    out: dict[str, str] = {}
    root = ET.parse(strings_xml).getroot()
    for elem in root.findall("string"):
        name = elem.attrib.get("name")
        if name and elem.text:
            out[name] = elem.text.strip()
    return out


def read_face_meta(face_dir: Path) -> dict:
    meta_file = face_dir / "face.json"
    if not meta_file.is_file():
        return {}
    return json.loads(meta_file.read_text(encoding="utf-8"))


def parse_manifest(manifest_path: Path, strings: dict[str, str]) -> dict[str, str | int]:
    root = ET.parse(manifest_path).getroot()
    ver_code = int(root.attrib.get(f"{ANDROID_NS}versionCode", "1"))
    ver_name = root.attrib.get(f"{ANDROID_NS}versionName", "1.0.0")
    uses_sdk = root.find("uses-sdk")
    min_sdk = int(uses_sdk.attrib.get(f"{ANDROID_NS}minSdkVersion", "34")) if uses_sdk is not None else 34
    app = root.find("application")
    label = app.attrib.get(f"{ANDROID_NS}label", "") if app is not None else ""
    if label.startswith("@string/"):
        label = strings.get(label.removeprefix("@string/"), label)
    wff_ver = 2
    if app is not None:
        for prop in app.findall("property"):
            if prop.attrib.get(f"{ANDROID_NS}name") == "com.google.wear.watchface.format.version":
                wff_ver = int(prop.attrib.get(f"{ANDROID_NS}value", "2"))
    return {
        "displayName": label,
        "versionCode": ver_code,
        "versionName": ver_name,
        "minSdkVersion": min_sdk,
        "wffVersion": wff_ver,
    }


def sanitize_package_segment(slug: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]", "", slug.lower())
    if not cleaned or not cleaned[0].isalpha():
        cleaned = "f" + cleaned
    return cleaned


def xml_escape(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "\\'")
    )


def build_face(
    face_dir: Path,
    sdk_dir: Path,
    aapt2: str,
    zipalign: str,
    apksigner: str,
    validator_jar: Path,
    signing: tuple[str, str, str, str],
) -> dict:
    slug = face_dir.name
    seg = sanitize_package_segment(slug)
    wfp_pkg = f"{HUB_PACKAGE}.watchfacepush.{seg}"
    strings = read_strings(face_dir / "res" / "values" / "strings.xml")
    meta = parse_manifest(face_dir / "AndroidManifest.xml", strings)
    store_meta = read_face_meta(face_dir)
    display_name = str(store_meta.get("displayName") or meta["displayName"] or slug)

    is_paid = bool(store_meta.get("isPaid", False))
    product_id = str(store_meta.get("productId", "")).strip()
    if is_paid and not product_id:
        raise ValueError(f"Paid watch face '{slug}' must define a non-empty productId in face.json")

    ks, alias, store_pass, key_pass = signing
    android_jar = sdk_dir / "platforms" / "android-36" / "android.jar"

    with tempfile.TemporaryDirectory(prefix=f"wfp-{slug}-") as tmp_str:
        tmp = Path(tmp_str)
        # Rewrite package name to <HUB_PACKAGE>.watchfacepush.<face>
        manifest_src = (face_dir / "AndroidManifest.xml").read_text(encoding="utf-8")
        manifest_dst, n_subs = re.subn(r'package="[^"]+"', f'package="{wfp_pkg}"', manifest_src, count=1)
        if n_subs != 1:
            raise ValueError(f"Could not replace package attribute in {face_dir / 'AndroidManifest.xml'}")
        manifest_file = tmp / "AndroidManifest.xml"
        manifest_file.write_text(manifest_dst, encoding="utf-8")

        compiled = tmp / "compiled.zip"
        base_apk = tmp / "base.apk"
        aligned_apk = tmp / "aligned.apk"
        signed_apk = tmp / f"{slug}.apk"

        subprocess.run([aapt2, "compile", "--dir", str(face_dir / "res"), "-o", str(compiled)], check=True)
        subprocess.run(
            [aapt2, "link", "-I", str(android_jar), "--manifest", str(manifest_file), "-o", str(base_apk), str(compiled)],
            check=True,
        )
        subprocess.run([zipalign, "-f", "4", str(base_apk), str(aligned_apk)], check=True)
        subprocess.run(
            [
                apksigner,
                "sign",
                "--ks",
                ks,
                "--ks-key-alias",
                alias,
                "--ks-pass",
                f"pass:{store_pass}",
                "--key-pass",
                f"pass:{key_pass}",
                "--out",
                str(signed_apk),
                str(aligned_apk),
            ],
            check=True,
        )

        # Validate with Google's Watch Face Push validator CLI and extract token
        proc = subprocess.run(
            [
                "java",
                "-jar",
                str(validator_jar),
                "--apk_path",
                str(signed_apk),
                "--package_name",
                HUB_PACKAGE,
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        output = (proc.stdout or "") + "\n" + (proc.stderr or "")
        match = re.search(r"generated token:\s*(\S+)", output)
        if proc.returncode != 0 or not match:
            raise RuntimeError(f"validator-push-cli failed for {slug}:\n{output}")
        token = match.group(1)

        apk_bytes = signed_apk.read_bytes()
        sha256 = hashlib.sha256(apk_bytes).hexdigest()

        out_apk = PHONE_CATALOG_DIR / f"{slug}.apk"
        shutil.copy2(signed_apk, out_apk)

        preview_src = face_dir / "res" / "drawable" / "preview.png"
        preview_name = f"preview_{slug}.png"
        if preview_src.is_file():
            shutil.copy2(preview_src, PHONE_CATALOG_DIR / preview_name)
        else:
            preview_name = ""

        entry = {
            "slug": slug,
            "displayName": display_name,
            "category": str(store_meta.get("category", "Watch Face")),
            "packageName": wfp_pkg,
            "versionCode": meta["versionCode"],
            "versionName": meta["versionName"],
            "minSdkVersion": meta["minSdkVersion"],
            "wffVersion": meta["wffVersion"],
            "apkAsset": f"catalog/{slug}.apk",
            "previewAsset": f"catalog/{preview_name}" if preview_name else "",
            "sizeBytes": len(apk_bytes),
            "sha256": sha256,
            "validationToken": token,
            "isPaid": is_paid,
            "productId": product_id,
            "suggestedPrice": str(store_meta.get("suggestedPrice", "Free" if not is_paid else "$1.99")),
            "isDefaultWearFace": bool(store_meta.get("isDefaultWearFace", slug == DEFAULT_FACE)),
            "sortOrder": int(store_meta.get("sortOrder", 100)),
            "description": str(store_meta.get("description", f"{display_name} watch face for Wear OS 6+")),
            "features": list(store_meta.get("features", [])),
        }
        tier = f"PAID ({product_id}, {entry['suggestedPrice']})" if is_paid else "FREE"
        print(f"[ok] {slug} -> {wfp_pkg} v{meta['versionName']} [{tier}] ({len(apk_bytes):,} bytes, token verified)")
        return entry


def main() -> None:
    sdk_dir = Path(os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT") or "/opt/android-sdk")
    aapt2 = find_sdk_tool("aapt2", sdk_dir)
    zipalign = find_sdk_tool("zipalign", sdk_dir)
    apksigner = find_sdk_tool("apksigner", sdk_dir)
    validator_jar = find_validator_jar()
    signing = load_signing_config()

    PHONE_CATALOG_DIR.mkdir(parents=True, exist_ok=True)
    WEAR_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    WEAR_VALUES_DIR.mkdir(parents=True, exist_ok=True)

    # Clean stale catalog artifacts
    for p in PHONE_CATALOG_DIR.iterdir():
        if p.is_file():
            p.unlink()

    face_dirs = sorted(
        d for d in FACES_DIR.iterdir()
        if d.is_dir() and (d / "AndroidManifest.xml").is_file() and (d / "res" / "raw" / "watchface.xml").is_file()
    )
    if not face_dirs:
        raise RuntimeError(f"No watch faces found under {FACES_DIR}")

    entries = [
        build_face(d, sdk_dir, aapt2, zipalign, apksigner, validator_jar, signing)
        for d in face_dirs
    ]
    entries.sort(key=lambda e: (e["sortOrder"], e["displayName"].lower()))

    catalog = {
        "appName": "WatchFacerPro",
        "hubPackage": HUB_PACKAGE,
        "faces": entries,
    }
    (PHONE_CATALOG_DIR / "catalog.json").write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")

    # Bundle a FREE default watch face APK + token into the Wear OS bridge app
    # Never bundle a paid face as default_watchface.apk unless explicitly requested.
    default_entry = next(
        (e for e in entries if e["isDefaultWearFace"] and not e["isPaid"]),
        next(
            (e for e in entries if e["slug"] == DEFAULT_FACE),
            next((e for e in entries if not e["isPaid"]), entries[0]),
        ),
    )
    if default_entry["isPaid"]:
        print(f"[warn] Default Wear OS watch face '{default_entry['slug']}' is marked paid.")

    shutil.copy2(PHONE_CATALOG_DIR / f"{default_entry['slug']}.apk", WEAR_ASSETS_DIR / "default_watchface.apk")
    wfp_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<!-- Auto-generated by companion/tools/build_catalog.py -->
<resources>
    <string name="default_wf_token" translatable="false">{xml_escape(default_entry["validationToken"])}</string>
    <string name="default_wf_pkg" translatable="false">{xml_escape(default_entry["packageName"])}</string>
    <string name="default_wf_name" translatable="false">{xml_escape(default_entry["displayName"])}</string>
    <integer name="default_wf_version_code">{default_entry["versionCode"]}</integer>
</resources>
"""
    (WEAR_VALUES_DIR / "wfp_default.xml").write_text(wfp_xml, encoding="utf-8")
    print(f"[done] Built WatchFacerPro catalog with {len(entries)} watch face(s). Default Wear face: {default_entry['slug']}")


if __name__ == "__main__":
    main()
