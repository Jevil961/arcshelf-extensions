"""Create a standalone feature APK project from a local ArcShelf SDK checkout."""
from pathlib import Path
import argparse
import json
import re
import shutil


def create(target: Path, package: str, name: str, sdk: Path) -> None:
    if not re.fullmatch(r'[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*){2,12}', package):
        raise ValueError('Use your own reverse-domain package name')
    if package.startswith('com.arcshelf.'):
        raise ValueError('Use your own namespace, not the SDK author namespace')
    if not name.strip() or len(name) > 80 or any(ord(c) < 32 for c in name):
        raise ValueError('Invalid display name')
    if target.exists():
        raise ValueError('Destination already exists; nothing was overwritten')
    java = sdk / 'plugins/sdk/src/main/java'
    if not (java / 'com/arcshelf/plugin/sdk/FeaturePluginService.java').is_file():
        raise ValueError('This checkout does not contain Feature API 1')
    if not (sdk / 'LICENSE').is_file():
        raise ValueError('The SDK license is required')
    target.mkdir(parents=True)
    for wrapper in ('gradlew', 'gradlew.bat', 'gradle/wrapper/gradle-wrapper.jar', 'gradle/wrapper/gradle-wrapper.properties'):
        source = sdk / wrapper
        (target / wrapper).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target / wrapper)
    shutil.copytree(java, target / 'sdk/src/main/java')
    shutil.copyfile(sdk / 'LICENSE', target / 'sdk/LICENSE')
    sdk_assets = target / 'sdk/src/main/assets'
    sdk_assets.mkdir(parents=True)
    shutil.copyfile(sdk / 'LICENSE', sdk_assets / 'arcshelf-sdk-license.txt')
    (target / 'gradlew').chmod(0o755)
    (target / 'sdk/src/main/AndroidManifest.xml').write_text('<manifest/>\n', encoding='utf-8')
    (target / 'sdk/build.gradle.kts').write_text('plugins { id("com.android.library") }\nandroid { namespace = "com.arcshelf.plugin.sdk"; compileSdk = 36; defaultConfig { minSdk = 24 }; compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 } }\n', encoding='utf-8')
    (target / 'settings.gradle.kts').write_text('pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }\ndependencyResolutionManagement { repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS); repositories { google(); mavenCentral() } }\nrootProject.name = "ReadingFeature"\ninclude(":sdk", ":plugin")\n', encoding='utf-8')
    (target / 'build.gradle.kts').write_text('plugins { id("com.android.application") version "9.0.1" apply false; id("com.android.library") version "9.0.1" apply false }\n', encoding='utf-8')
    module = target / 'plugin'
    assets = module / 'src/main/assets'; assets.mkdir(parents=True)
    service = module / 'src/main/java' / package.replace('.', '/'); service.mkdir(parents=True)
    (module / 'build.gradle.kts').write_text(f'plugins {{ id("com.android.application") }}\nandroid {{ namespace = "{package}"; compileSdk = 36; defaultConfig {{ applicationId = namespace; minSdk = 24; targetSdk = 36; versionCode = 1; versionName = "1.0.0" }}; compileOptions {{ sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }} }}\ndependencies {{ implementation(project(":sdk")) }}\n', encoding='utf-8')
    desc = dict(api_version=1, kind='feature', package_name=package, service=f'{package}.ToolsService', name=name, author='Your name', license='Choose your license', description='Processes only the text explicitly supplied by the user', min_host_build=103, actions=[dict(id='text.trim', title='Trim text', description='Returns a copy without modifying the book', contexts=['global','reader'], permissions=['selection.read'], timeout_seconds=60)])
    (assets / 'arcshelf-feature.json').write_text(json.dumps(desc, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    (service / 'ToolsService.java').write_text(f'package {package};\nimport org.json.JSONObject;\nimport com.arcshelf.plugin.sdk.FeaturePluginService;\npublic final class ToolsService extends FeaturePluginService {{\n    protected JSONObject executeAction(String action, JSONObject parameters, JSONObject context, Progress progress) throws Exception {{\n        progress.checkCancelled();\n        if (!action.equals("text.trim")) throw new IllegalArgumentException("Unsupported action");\n        return new JSONObject().put("title", "Trimmed text").put("text", context.optString("text", "").trim());\n    }}\n}}\n', encoding='utf-8')
    (module / 'src/main/AndroidManifest.xml').write_text('''<manifest xmlns:android="http://schemas.android.com/apk/res/android">
<application android:label="Reading tool" android:allowBackup="false" android:usesCleartextTraffic="false">
<provider android:name="com.arcshelf.plugin.sdk.FeaturePluginProvider" android:authorities="${applicationId}.arcshelf.feature" android:exported="true"/>
<service android:name=".ToolsService" android:exported="true"><intent-filter><action android:name="com.arcshelf.plugin.FEATURE_V1"/></intent-filter></service>
<activity android:name="com.arcshelf.plugin.sdk.PluginEntryActivity" android:exported="true" android:theme="@android:style/Theme.NoDisplay"><intent-filter><action android:name="com.arcshelf.plugin.ACTIVATE_V1"/><category android:name="android.intent.category.DEFAULT"/></intent-filter></activity>
</application></manifest>
''', encoding='utf-8')
    (target / '.gitignore').write_text('.gradle/\n.kotlin/\n**/build/\nlocal.properties\n*.apk\n*.jks\n*.keystore\n*.clixml\n.env\n', encoding='utf-8')
    (target / 'README.md').write_text(f'# {name}\n\nFeature API 1 requires ArcShelf build 103. Edit plugin/src/main/assets/arcshelf-feature.json and ToolsService.java. Build with `gradlew.bat :plugin:assembleRelease`, then sign the unsigned APK with your own permanent author certificate. Do not publish a debug-signed APK or keys. This starter implements text.trim; replace the author/license and verify it in ArcShelf before publishing.\n\nPublish in your own GitHub repository and Releases, add topic `arcshelf-plugin` and a market v2 feature entry. See the ArcShelf SDK feature API documentation. Installation and per-action data grants remain explicit user decisions.\n', encoding='utf-8')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--directory', required=True, type=Path)
    cli.add_argument('--package', required=True)
    cli.add_argument('--name', required=True)
    cli.add_argument('--sdk', type=Path, default=Path(__file__).resolve().parents[1])
    args = cli.parse_args()
    create(args.directory.resolve(), args.package, args.name, args.sdk.resolve())
    print(f'Created {args.directory.resolve()} (no credentials, downloads or publishing)')
