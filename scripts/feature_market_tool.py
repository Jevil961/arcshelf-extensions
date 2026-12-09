"""Generate a market v2 entry from a formally signed feature APK. Never uploads."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess
import shutil
import os
import zipfile
import base64
from repository_validation import validate_plugin_icon
from urllib.parse import quote
from market_manifest_tool import validate_market_manifest


def generate(apk: Path, repo: str, tag: str, signer: str, identity: str) -> dict:
    if not 1 <= apk.stat().st_size <= 96 * 1024 * 1024:
        raise ValueError('Feature APK must be at most 96 MB')
    certificates = set()
    signer_path = Path(signer).resolve()
    if signer_path.suffix.lower() == '.bat':
        java = str(Path(os.environ['JAVA_HOME']) / 'bin/java.exe') if os.environ.get('JAVA_HOME') else shutil.which('java')
        if not java:
            raise ValueError('Set JAVA_HOME to a JDK before verifying APKs')
        command = [java, '-jar', str(signer_path.parent / 'lib/apksigner.jar')]
    else:
        command = [str(signer_path)]
    for low, high in ((24,27),(28,32),(33,36)):
        result = subprocess.run([*command, 'verify', '--print-certs', '--min-sdk-version', str(low), '--max-sdk-version', str(high), str(apk)], capture_output=True, text=True, check=True)
        matches = re.findall(r'certificate SHA-256 digest: ([0-9a-f]{64})', result.stdout)
        if len(matches) != 1:
            raise ValueError('APK must have exactly one current author signer')
        certificates.add(matches[0])
    if len(certificates) != 1:
        raise ValueError('Signer differs across supported Android API ranges')
    with zipfile.ZipFile(apk) as archive:
        info = archive.getinfo('assets/arcshelf-feature.json')
        if not 1 <= info.file_size <= 65536:
            raise ValueError('Feature descriptor is oversized')
        descriptor = json.loads(archive.read(info).decode('utf-8'))
        icon = None
        if descriptor.get('icon') == 'assets/arcshelf-plugin-icon.png':
            info = archive.getinfo('assets/arcshelf-plugin-icon.png')
            if not 57 <= info.file_size <= 32768:
                raise ValueError('Icon is oversized')
            icon = archive.read(info)
            validate_plugin_icon(icon)
    if descriptor.get('kind') != 'feature' or descriptor.get('api_version') != 1:
        raise ValueError('Expected Feature API 1')
    # Read Android's actual manifest version, rather than trusting author JSON.
    aapt = Path(signer).with_name('aapt.exe' if Path(signer).suffix == '.bat' else 'aapt')
    badging = subprocess.check_output([str(aapt), 'dump', 'badging', str(apk)], text=True, encoding='utf-8')
    match = re.search(r"package: name='([^']+)' versionCode='([0-9]+)' versionName='([^']+)'", badging)
    if not match or match[1] != descriptor['package_name']:
        raise ValueError('APK package does not match descriptor')
    with apk.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    entry = dict(id=identity,kind='feature',name=descriptor['name'],summary=descriptor['description'][:160],description=descriptor['description'],author=descriptor['author'],license=descriptor['license'],version_name=match[3],version_code=int(match[2]),min_host_build=descriptor['min_host_build'],category='tools',capabilities=['feature_actions'],platforms=['android'],screenshots=[],package_name=match[1],download_url=f'https://github.com/{repo}/releases/download/{quote(tag,safe="")}/{quote(apk.name,safe="")}',file_size=apk.stat().st_size,file_sha256=digest,certificate_sha256=next(iter(certificates)))
    result = dict(market_version=2,plugins=[entry])
    if icon:
        entry.update(icon_base64=base64.b64encode(icon).decode('ascii'),icon_sha256=hashlib.sha256(icon).hexdigest())
    validate_market_manifest(result,repo)
    return result


if __name__ == '__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--apk',required=True,type=Path);cli.add_argument('--repo',required=True)
    cli.add_argument('--tag',required=True);cli.add_argument('--id',required=True)
    cli.add_argument('--apksigner',required=True);cli.add_argument('--output',required=True,type=Path)
    args=cli.parse_args()
    result=generate(args.apk,args.repo,args.tag,args.apksigner,args.id)
    with args.output.open('x',encoding='utf-8') as stream:json.dump(result,stream,ensure_ascii=False,indent=2);stream.write('\n')
    print(f'Wrote {args.output}; upload APK and metadata together in your own repository')
