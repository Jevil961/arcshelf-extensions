"""Check the standalone public SDK, contribution surface and release boundaries."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlsplit

from plugin_repository_tool import load_json, verify_repository
from repository_validation import validate_descriptor
from market_manifest_tool import validate_market_manifest

ROOT = Path(__file__).resolve().parents[1]
ANDROID = "{http://schemas.android.com/apk/res/android}"
FORBIDDEN_SUFFIXES = {".jks", ".keystore", ".clixml", ".dpapi", ".key", ".pem", ".p12", ".pfx", ".apk", ".arcshelf-secrets", ".log", ".zip", ".so", ".dll"}


def project_files() -> list[Path]:
    result = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
                            cwd=ROOT, capture_output=True, check=True)
    return sorted({ROOT / name.decode("utf-8") for name in result.stdout.split(b"\0") if name})


def check_file(path: Path) -> None:
    relative = path.relative_to(ROOT)
    if (path.suffix.lower() in FORBIDDEN_SUFFIXES or path.name.startswith(".env")
            or relative.parts[0] in {"deploy_server", "data", "release-assets", "plugin-releases", "flutter"}
            or {"build", ".gradle", ".venv", "__pycache__"} & set(relative.parts)):
        raise ValueError(f"Private, executable or generated file in source tree: {relative}")
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"Missing or symlinked project file: {relative}")
    data = path.read_bytes()
    if path.suffix.lower() == ".jar" and relative.as_posix() != "gradle/wrapper/gradle-wrapper.jar":
        raise ValueError("Only the checksum-validated Gradle wrapper JAR belongs in source control")
    if path.suffix.lower() in {".png", ".jar"}:
        return
    text = data.decode("utf-8-sig")
    patterns = [r"-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----",
                r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{30,})\b",
                r"(?im)^\s*(?:password|cookie|authorization)\s*[:=]\s*['\"](?:Bearer )?[A-Za-z0-9+/_=-]{16,}"]
    if any(re.search(pattern, text) for pattern in patterns):
        raise ValueError(f"Possible credential in {relative}; inspect locally, do not print it")
    if path.suffix == ".md":
        targets = re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'<img\b[^>]*\bsrc="([^"]+)"', text)
        for target in targets:
            url = urlsplit(target)
            if url.scheme or target.startswith("#"):
                continue
            destination = (path.parent / unquote(url.path)).resolve()
            if not destination.is_relative_to(ROOT) or not destination.exists():
                raise ValueError(f"Broken local documentation link in {relative}: {target}")


def check_modules() -> int:
    packages = set()
    count = 0
    for path in sorted((ROOT / "plugins").glob("*/src/main/assets/arcshelf-plugin.json")):
        descriptor = validate_descriptor(load_json(path))
        package = descriptor["package_name"]
        if package in packages:
            raise ValueError("Duplicate Android plugin package")
        packages.add(package)
        module = path.parents[3]
        manifest = ET.parse(module / "src/main/AndroidManifest.xml").getroot()
        permissions = {node.get(ANDROID + "name") for node in manifest.findall("uses-permission")}
        if not permissions <= {"android.permission.INTERNET", "android.permission.ACCESS_NETWORK_STATE"}:
            raise ValueError(f"Unexpected plugin permission: {module.name}")
        app = manifest.find("application")
        if app is None or app.get(ANDROID + "usesCleartextTraffic") != "false":
            raise ValueError(f"Plugin must declare HTTPS-only traffic: {module.name}")
        provider = app.find("provider")
        if (provider is None or provider.get(ANDROID + "name") != "com.arcshelf.plugin.sdk.SourcePluginProvider"
                or provider.get(ANDROID + "authorities") != "${applicationId}.arcshelf.plugin"
                or provider.get(ANDROID + "exported") != "true"):
            raise ValueError(f"Missing API 1 Provider: {module.name}")
        services = app.findall("service")
        if not any(node.get(ANDROID + "exported") == "true" and any(
                action.get(ANDROID + "name") == "com.arcshelf.plugin.SOURCE_V1"
                for action in node.findall("intent-filter/action")) for node in services):
            raise ValueError(f"Missing API 1 service: {module.name}")
        gradle = (module / "build.gradle.kts").read_text("utf-8")
        if f'namespace = "{package}"' not in gradle or "minSdk = 24" not in gradle or "targetSdk = 36" not in gradle:
            raise ValueError(f"Plugin Gradle identity/API mismatch: {module.name}")
        if descriptor.get("icon"):
            from repository_validation import validate_plugin_icon
            icon = (module / "src/main" / descriptor["icon"]).read_bytes()
            validate_plugin_icon(icon)
            if icon != (module / "src/main/res/drawable/plugin_icon.png").read_bytes():
                raise ValueError(f"Installer icon differs from market icon: {module.name}")
        count += 1
    if count == 0:
        raise ValueError("No example plugin modules found")
    return count


def check_workflows() -> int:
    count = 0
    for path in (ROOT / ".github/workflows").glob("*.yml"):
        text = path.read_text("utf-8")
        if re.search(r"^\s*pull_request_target\s*:", text, re.M):
            raise ValueError("Do not execute PR code from a privileged trigger")
        for action in re.findall(r"uses:\s*([^\s#]+)", text):
            if not re.fullmatch(r"[A-Za-z0-9_./-]+@[0-9a-f]{40}", action):
                raise ValueError(f"Action is not pinned to a commit in {path.name}")
        if path.name == "validate.yml" and ("contents: write" in text or "secrets." in text):
            raise ValueError("PR validation cannot receive publisher credentials or write permission")
        if path.name == "refresh-index.yml" and ("pull_request" in text or "schedule:" in text):
            raise ValueError("Optional publisher signing must remain a maintainer-only manual workflow")
        count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--min-valid-days", type=int, default=0)
    args = parser.parse_args()
    files = project_files()
    for path in files:
        check_file(path)
    validate_market_manifest(load_json(ROOT / 'arcshelf-plugin.json'), 'Jevil961/arcshelf-extensions')
    if (ROOT / 'arcshelf-plugin.v2.json').exists():
        validate_market_manifest(load_json(ROOT / 'arcshelf-plugin.v2.json'), 'Jevil961/arcshelf-extensions')
    wrapper = (ROOT / "gradle/wrapper/gradle-wrapper.properties").read_text("utf-8")
    if not re.search(r"(?m)^distributionSha256Sum=[0-9a-f]{64}$", wrapper):
        raise ValueError("Gradle distribution checksum missing")
    result = {"files": len(files), "modules": check_modules(), "workflows": check_workflows(),
              "repository": verify_repository(ROOT),
              "wrapper_jar_sha256": hashlib.sha256((ROOT / "gradle/wrapper/gradle-wrapper.jar").read_bytes()).hexdigest()}
    if result["repository"]["expires_at"] - int(time.time()) < args.min_valid_days * 86400:
        raise ValueError("Repository index needs renewal before the configured validity margin")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
