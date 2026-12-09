"""Create a new neutral ArcShelf APK/JSON project from a pinned SDK checkout.

No network, credentials, Git mutation, signing or publishing. Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import quote, urlsplit
from xml.sax.saxutils import escape

SDK_COMMIT = '70e00f6dfb3072f2c37fb6260c2546d9b74b320d'
SDK_REMOTE = 'https://github.com/Jevil961/arcshelf-extensions'
TOOLS = ('plugin_repository_tool.py', 'repository_validation.py',
         'market_manifest_tool.py', 'windows_dpapi.py')


def sdk_blob(root: Path, commit: str, name: str) -> bytes:
    process = subprocess.run(['git', '-c', f'safe.directory={root.as_posix()}',
                              '-C', str(root), 'show', f'{commit}:{name}'],
                             capture_output=True, timeout=45)
    if process.returncode:
        raise ValueError(f'SDK file unavailable at selected commit: {name}')
    return process.stdout


def text_json(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def validate(args: argparse.Namespace) -> None:
    if not re.fullmatch(r'[a-z][a-z0-9_-]{0,31}', args.id):
        raise ValueError('id must match [a-z][a-z0-9_-]{0,31}')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}', args.repo) or args.repo.split('/')[-1] in {'.', '..'}:
        raise ValueError('repo must be AUTHOR/REPO')
    if not re.fullmatch(r'[0-9a-f]{40}', args.sdk_ref):
        raise ValueError('sdk-ref must be a reviewed full commit ID')
    if not 1 <= args.version_code <= 2147483647:
        raise ValueError('version-code must be a positive Android integer')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+-]{0,39}', args.version_name):
        raise ValueError('version-name must use letters, digits, dot, underscore, plus or hyphen')
    for label, value, maximum in [('name', args.name, 80), ('author', args.author, 80),
                                   ('version-name', args.version_name, 40), ('license', args.license, 100)]:
        if not 1 <= len(value.strip()) <= maximum or any(ord(c) < 32 for c in value):
            raise ValueError(f'Invalid {label}')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*', args.branch) or any(p in {'.', '..'} for p in args.branch.split('/')):
        raise ValueError('Use an ordinary Git branch name without path traversal')
    url = urlsplit(args.base_url)
    if (url.scheme != 'https' or not url.hostname or url.username or url.password
            or url.port not in (None, 443) or url.query or url.fragment
            or any(ord(c) < 33 for c in args.base_url)
            or not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,24}', url.hostname)
            or '..' in url.hostname or url.hostname.endswith(('.local', '.localhost', '.internal'))):
        raise ValueError('base-url must be a public HTTPS domain without credentials, query or fragment')
    if args.kind == 'apk':
        if not args.package or not re.fullmatch(r'[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*){2,12}', args.package):
            raise ValueError('APK requires a valid lowercase --package')
        if args.package.startswith('com.arcshelf.'):
            raise ValueError('Use your own author namespace, not the official ArcShelf namespace')
        keywords = set('class interface package public private protected static final import return new default switch case enum native void int long short byte boolean true false null if else for while do try catch throw throws super this extends implements abstract assert break continue float double char instanceof synchronized transient volatile const goto strictfp record var yield'.split())
        if set(args.package.split('.')) & keywords:
            raise ValueError('Package segments must not be Java keywords')


def build_files(args: argparse.Namespace) -> dict[str, bytes]:
    sdk = args.sdk_checkout.resolve()
    # Verify identity and read committed blobs, never arbitrary working-tree files.
    process = subprocess.run(['git', '-c', f'safe.directory={sdk.as_posix()}', '-C', str(sdk),
                              'remote', 'get-url', 'origin'], capture_output=True, timeout=30)
    if process.returncode or process.stdout.decode('utf-8').strip().removesuffix('.git').lower() != SDK_REMOTE.lower():
        raise ValueError('SDK origin must be the official HTTPS extensions repository')
    files = {}
    def put(name: str, value: str | bytes) -> None:
        files[name] = value.encode('utf-8') if isinstance(value, str) else value
    def copy(source: str, target: str | None = None) -> None:
        put(target or source, sdk_blob(sdk, args.sdk_ref, source))
    copy('LICENSE', 'LICENSE.sdk.txt')
    copy('requirements-tools.txt')
    for tool in TOOLS:
        copy('scripts/' + tool)
    put('THIRD_PARTY_NOTICES.md', f'# Third-party code\n\nArcShelf SDK and repository tools: {SDK_REMOTE}\n\nPinned upstream commit: `{args.sdk_ref}`. MIT license: [LICENSE.sdk.txt](LICENSE.sdk.txt).\n\nAuthor implementation license: {args.license}. Add the chosen full license before publication.\n')
    put('.gitignore', '''.gradle/
**/.gradle/
**/build/
local.properties
**/local.properties
.idea/
.vscode/
__pycache__/
*.pyc
.venv/
.runtime/
plugin-releases/
release-assets/
*.apk
*.jks
*.keystore
*.clixml
*.dpapi
*.pem
*.key
*.arcshelf-secrets
.env
.env.*
*.log
*.har
*.db
*.sqlite*
secrets/
data/
''')
    branch = quote(args.branch, safe='')
    raw = f'https://raw.githubusercontent.com/{args.repo}/{branch}/'
    entry = dict(id=args.id, kind=args.kind, name=args.name, summary='待完成适配，请勿发布骨架',
                 description='尚未完成站点适配；实现并在 ArcShelf 验证后再发布。',
                 author=args.author, license=args.license, version_name=args.version_name,
                 version_code=args.version_code, min_host_build=81,
                 content_types=[args.content_type], screenshots=[])
    if args.kind == 'json':
        rules = dict(arcshelf_source=1, id=args.id, name=args.name, base_url=args.base_url,
                     content_type=args.content_type, search_url='/search?q={{key}}&page={{page}}',
                     search=dict(bookList='.book', name='.title@text', bookUrl='a@href',
                                 coverUrl='img@src', author='.author@text'),
                     info=dict(name='h1@text', author='.author@text', tocUrl='#toc@href'),
                     toc=dict(chapterList='.chapter', chapterName='text', chapterUrl='href',
                              nextTocUrl='#next-toc@href'),
                     content=dict(content='#content@html' if args.content_type == 'novel' else '.pages img@src',
                                  nextContentUrl='#next-content@href'), headers={})
        put('rules.json', text_json(rules))
        entry['download_url'] = f'https://github.com/{args.repo}/releases/download/v{quote(args.version_name, safe="")}/rules.json'
        put('entry.json', text_json(entry))
        instructions = 'Replace the example selectors in rules.json with the real authorized site rules. Validate in ArcShelf, upload immutable Release rules.json, then generate arcshelf-plugin.json with the market tool. entry.json is authoring input, not an installable market file.'
    else:
        for path in ('gradlew', 'gradlew.bat', 'gradle/wrapper/gradle-wrapper.jar', 'gradle/wrapper/gradle-wrapper.properties'):
            copy(path)
        for java in ('PluginEntryActivity', 'PluginWire', 'SourcePluginProvider', 'SourcePluginService'):
            copy(f'plugins/sdk/src/main/java/com/arcshelf/plugin/sdk/{java}.java')
        copy('plugins/sdk/src/main/AndroidManifest.xml')
        copy('scripts/build_source_plugins.ps1')
        put('plugins/settings.gradle.kts', '''pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS); repositories { google(); mavenCentral() } }
rootProject.name = "Author-ArcShelf-Plugin"
include(":sdk", ":plugin")
''')
        put('plugins/build.gradle.kts', '''plugins {
    id("com.android.library") version "9.0.1" apply false
    id("com.android.application") version "9.0.1" apply false
}
''')
        put('plugins/gradle.properties', 'org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8\nandroid.useAndroidX=true\nandroid.builtInKotlin=false\n')
        put('plugins/sdk/build.gradle.kts', '''plugins { id("com.android.library") }
android {
    namespace = "com.arcshelf.plugin.sdk"
    compileSdk = 36
    defaultConfig { minSdk = 24 }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
}
''')
        put('plugins/plugin/build.gradle.kts', '''plugins { id("com.android.application") }
android {
    namespace = PACKAGE
    compileSdk = 36
    defaultConfig { applicationId = namespace; minSdk = 24; targetSdk = 36; versionCode = CODE; versionName = VERSION }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
}
dependencies { implementation(project(":sdk")) }
'''.replace('PACKAGE', json.dumps(args.package)).replace('CODE', str(args.version_code)).replace('versionName = VERSION', 'versionName = ' + json.dumps(args.version_name)))
        service = args.package + '.ReaderService'
        descriptor = dict(api_version=1, package_name=args.package, name=args.name, author=args.author,
                          description='尚未完成站点适配，请勿发布骨架', service=service, min_host_build=81,
                          sources=[dict(id=args.id, name=args.name, content_type=args.content_type,
                                        base_url=args.base_url, referer=args.base_url.rstrip('/') + '/',
                                        allowed_hosts=[urlsplit(args.base_url).hostname],
                                        capabilities=['search', 'work', 'chapter'], discover_views=[])])
        put('plugins/plugin/src/main/assets/arcshelf-plugin.json', text_json(descriptor))
        put('plugins/plugin/src/main/AndroidManifest.xml', '''<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET" />
    <application android:label="@string/plugin_name" android:allowBackup="false" android:usesCleartextTraffic="false">
        <provider android:name="com.arcshelf.plugin.sdk.SourcePluginProvider" android:authorities="${applicationId}.arcshelf.plugin" android:exported="true" />
        <activity android:name="com.arcshelf.plugin.sdk.PluginEntryActivity" android:exported="true" android:theme="@android:style/Theme.NoDisplay">
            <intent-filter><action android:name="com.arcshelf.plugin.ACTIVATE_V1" /><category android:name="android.intent.category.DEFAULT" /></intent-filter>
        </activity>
        <service android:name="SERVICE" android:exported="true">
            <intent-filter><action android:name="com.arcshelf.plugin.SOURCE_V1" /></intent-filter>
        </service>
    </application>
</manifest>
'''.replace('SERVICE', service))
        resource_name = args.name.replace('\\', '\\\\').replace("'", "\\'").replace('"', '\\"')
        if resource_name.startswith(('@', '?')):
            resource_name = '\\' + resource_name
        put('plugins/plugin/src/main/res/values/strings.xml',
            '<resources><string name="plugin_name" formatted="false">' + escape(resource_name) + '</string></resources>\n')
        put('plugins/plugin/src/main/java/' + args.package.replace('.', '/') + '/ReaderService.java', '''package PACKAGE;

import com.arcshelf.plugin.sdk.SourcePluginService;
import org.json.JSONObject;

public final class ReaderService extends SourcePluginService {
    @Override protected Object executeRequest(String source, String method, JSONObject args) throws Exception {
        if (!SOURCE.equals(source)) throw new IllegalArgumentException("Unknown source");
        if (Thread.currentThread().isInterrupted()) throw new InterruptedException("Request cancelled");
        // Implement search/work/chapter using request-local state and bounded HTTP.
        // Never return incomplete pages as a successful full chapter.
        throw new UnsupportedOperationException("Adapter not implemented; do not publish this scaffold");
    }
}
'''.replace('PACKAGE', args.package).replace('SOURCE', json.dumps(args.id)))
        put('build.ps1', '''param([string]$Keystore = '', [string]$CredentialFile = '', [string]$Alias = 'author-plugin')
$ErrorActionPreference = 'Stop'
$authorSigning = Join-Path $env:USERPROFILE '.arcshelf/signing'
if (-not $Keystore) { $Keystore = Join-Path $authorSigning 'ID-author.jks' }
if (-not $CredentialFile) { $CredentialFile = Join-Path $authorSigning 'ID-author-credentials.clixml' }
& (Join-Path $PSScriptRoot 'scripts/build_source_plugins.ps1') -Modules @('plugin') -Keystore $Keystore -CredentialFile $CredentialFile -Alias $Alias
'''.replace('ID', args.id))
        descriptor_repo = dict(repository_version=1, name=args.name, homepage=f'https://github.com/{args.repo}',
                               key_id=args.id + '-publisher', public_key='',
                               indexes={'com.arcshelf.community': raw + 'index.community.json',
                                        'com.arcshelf.community.debug': raw + 'index.community-debug.json'})
        put('repository.json', text_json(descriptor_repo))
        for host, filename in [('com.arcshelf.community', 'index.community.json'),
                               ('com.arcshelf.community.debug', 'index.community-debug.json')]:
            put(filename, text_json(dict(repository_version=1, sequence=0, host_package=host, plugins=[])))
        instructions = 'Implement ReaderService.java, update the APK descriptor, validate with ArcShelf, then use build.ps1 for author signing. Initialize and sign the empty repository before staging an APK. Do not publish the unsigned sequence-0 indexes or unimplemented adapter.'
    put('README.md', f'# {args.name}\n\n**Development scaffold: not an available plugin.**\n\n{instructions}\n\nKind: {args.kind}; content: {args.content_type}; author: {args.author}.\n\nSDK commit: `{args.sdk_ref}`.\n\nBefore publishing, choose and include your implementation license (currently {args.license}), keep LICENSE.sdk.txt and THIRD_PARTY_NOTICES.md, document supported features and limitations, upload artifacts to Releases, and add the `arcshelf-plugin` topic only when ready. Never commit signing keys, credentials or downloaded works.\n')
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kind', choices=['apk', 'json'], required=True)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--sdk-checkout', type=Path, required=True)
    parser.add_argument('--sdk-ref', default=SDK_COMMIT)
    parser.add_argument('--id', required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--author', required=True)
    parser.add_argument('--package')
    parser.add_argument('--content-type', choices=['novel', 'comic'], required=True)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--repo', required=True)
    parser.add_argument('--branch', default='main')
    parser.add_argument('--version-name', default='1.0.0')
    parser.add_argument('--version-code', type=int, default=1)
    parser.add_argument('--license', default='UNLICENSED')
    args = parser.parse_args()
    try:
        validate(args)
        project = args.project.expanduser().absolute()
        if project.exists() or project.is_symlink():
            raise ValueError('Project path already exists; refusing to overwrite')
        # Resolve all upstream inputs before creating the output directory.
        files = build_files(args)
        project.mkdir(parents=True, exist_ok=False)
        for name, data in files.items():
            path = project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as handle:
                handle.write(data)
        if (project / 'gradlew').exists():
            (project / 'gradlew').chmod(0o755)
        print(json.dumps({'created': str(project), 'kind': args.kind, 'files': len(files),
                          'sdk_commit': args.sdk_ref, 'published': False,
                          'adapter_complete': False}, ensure_ascii=True))
        return 0
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({'created': False, 'error': str(exc)}, ensure_ascii=True), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
