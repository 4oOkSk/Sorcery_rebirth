#!/usr/bin/env python3
"""Build using Python, librsvg, JDK, and the official Android SDK tools."""
import argparse
import concurrent.futures
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from artwork import ASSETS, ROOT, RESERVED_DRAWABLES, digest, helpers, icon_path, packaged_png, renderer_versions, require
APK_NAME = r'Sorcery_rebirth-[a-zA-Z0-9][a-zA-Z0-9._+-]*\.apk'


def run(command, **kwargs):
    subprocess.run([str(x) for x in command], cwd=ROOT, check=True, **kwargs)


def resources_to_stage():
    sources = []
    for directory in sorted((ROOT / 'app/res').iterdir()):
        require(directory.is_dir() and not directory.is_symlink() and directory.name in
                ('xml', 'values', 'values-zh-rCN', 'values-ja'), f'Unexpected resource directory: {directory}')
        for source in sorted(directory.iterdir()):
            require(source.is_file() and not source.is_symlink() and re.fullmatch('[a-z_]+[.]xml', source.name),
                    f'Unexpected resource: {source}')
            sources.append((source, Path(directory.name) / source.name))
    return sources


def validate_drawable_names(artwork, resources):
    generated = {}
    for source in artwork:
        if source.stem in generated:
            raise ValueError(f'Duplicate output drawable {source.stem}: {generated[source.stem]} and {source}')
        generated[source.stem] = source
    staged = set()
    for source, target in resources:
        if target.parent.name.split('-')[0] != 'drawable':
            continue
        name = target.stem.removesuffix('.9')
        if name in generated:
            raise ValueError(f'Duplicate output drawable {name}: {generated[name]} and {source}')
        key = target.parent, name
        if key in staged:
            raise ValueError(f'Duplicate drawable {name} in {target.parent}')
        staged.add(key)


def render(source, target, cache):
    if cache is None:
        target.write_bytes(packaged_png(source))
        return
    key = json.dumps([digest(source), source.suffix, renderer_versions(), digest(ROOT / 'tools/artwork.py')], sort_keys=True)
    cached = cache / (hashlib.sha256(key.encode()).hexdigest() + '.png')
    if not cached.is_file() or cached.is_symlink():
        with tempfile.TemporaryDirectory(dir=cache) as stage:
            tmp = Path(stage) / cached.name
            tmp.write_bytes(packaged_png(source))
            tmp.replace(cached)
    shutil.copyfile(cached, target)


def build_apk(build, sdk, version, jobs, cache):
    tools = sdk / 'build-tools' / version['build_tools']
    android = sdk / f'platforms/android-{version["target_sdk"]}/android.jar'
    originals = sorted((ROOT / 'artwork/original').glob('*.png'))
    catalog = json.loads((ROOT / 'catalog/icons.json').read_text(encoding='utf-8'))
    rebirth = [icon_path(ROOT, item) for item in catalog]
    support = helpers(ROOT)
    if {source.stem for source in support} != RESERVED_DRAWABLES:
        raise ValueError('SVG helpers must provide the app icon and three fallback drawables')
    resources = resources_to_stage()
    validate_drawable_names([*originals, *rebirth, *support], resources)

    drawable_dir = build / 'res/drawable-nodpi'
    drawable_dir.mkdir(parents=True)
    for directory in ('classes', 'dex', 'generated'):
        (build / directory).mkdir()
    for source in originals:
        shutil.copyfile(source, drawable_dir / source.name)
    for source, relative in resources:
        target = build / 'res' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    for filename, relative in ASSETS.items():
        source = ROOT / relative
        require(source.is_file() and source.resolve() == source and not source.name.startswith('.'),
                f'Unsafe asset: {source}')
        target = build / 'assets' / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)

    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as executor:
        sources = [*rebirth, *support]
        list(executor.map(lambda src: render(src, drawable_dir / f'{src.stem}.png', cache), sources))

    run([tools / 'aapt2', 'compile', '--no-crunch', '--dir', build / 'res', '-o', build / 'compiled.zip'])
    run([tools / 'aapt2', 'link', '-o', build / 'resources.apk', '-I', android,
         '--manifest', ROOT / 'app/AndroidManifest.xml', '-A', build / 'assets', '--java', build / 'generated',
         '--min-sdk-version', version['min_sdk'], '--target-sdk-version', version['target_sdk'],
         '--version-code', version['code'], '--version-name', version['name'], build / 'compiled.zip'])
    java = sorted((ROOT / 'app/src').rglob('*.java'))
    java.extend(sorted((build / 'generated').rglob('R.java')))
    run(['javac', '-encoding', 'UTF-8', '--release', '8', '-Xlint:all', '-Werror', '-classpath', android,
         '-d', build / 'classes', *java])
    run([tools / 'd8', '--lib', android, '--min-api', version['min_sdk'], '--output', build / 'dex',
         *sorted((build / 'classes').rglob('*.class'))])
    unsigned = build / 'unsigned.apk'
    shutil.copyfile(build / 'resources.apk', unsigned)
    with zipfile.ZipFile(unsigned, 'a') as apk:
        for dex in sorted((build / 'dex').glob('*.dex')):
            entry = zipfile.ZipInfo(dex.name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            apk.writestr(entry, dex.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    aligned = build / 'aligned.apk'
    run([tools / 'zipalign', '-f', '-p', '4', unsigned, aligned])
    return aligned


def development_key(alias, env):
    keystore = ROOT / '.local/debug.p12'
    keystore.parent.mkdir(exist_ok=True)
    with (keystore.parent / '.debug-key.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not keystore.exists():
            with tempfile.TemporaryDirectory(dir=keystore.parent, prefix='debug-key-') as stage:
                temporary_key = Path(stage) / keystore.name
                run(['keytool', '-genkeypair', '-keystore', temporary_key, '-storetype', 'PKCS12',
                     '-storepass:env', 'SORCERY_STORE_PASSWORD', '-keypass:env', 'SORCERY_STORE_PASSWORD',
                     '-alias', alias, '-keyalg', 'RSA', '-keysize', '3072', '-validity', '10000',
                     '-dname', 'CN=Sorcery Rebirth Development'], env=env)
                temporary_key.chmod(0o600)
                temporary_key.replace(keystore)
    return keystore


def publish_verified_apk(signed, output_dir):
    sha256 = digest(signed)
    output = output_dir / signed.name
    checksums = output_dir / 'SHA256SUMS'
    # Keep concurrent release and development builds from losing each other's entries.
    with (output_dir / '.publish.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for target in (output, checksums):
            if target.is_symlink() or (target.exists() and not target.is_file()):
                raise ValueError(f'Build output must be a regular file: {target}')
        entries = {}
        if checksums.is_file():
            for line in checksums.read_text(encoding='utf-8').splitlines():
                match = re.fullmatch(rf'([0-9a-f]{{64}})  ({APK_NAME})', line)
                if match and (output_dir / match[2]).is_file():
                    entries[match[2]] = match[1]
        entries[output.name] = sha256
        manifest = signed.with_name(checksums.name)
        manifest.write_text(''.join(f'{entries[name]}  {name}\n' for name in sorted(entries)), encoding='utf-8')
        previous = signed.with_name('previous.apk')
        if output.exists():
            previous.hardlink_to(output)
        signed.replace(output)
        try:
            manifest.replace(checksums)
        except OSError:
            if previous.exists():
                previous.replace(output)
            else:
                output.unlink()
            raise
    print(output.name, output.stat().st_size, sha256)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk', default=os.environ.get('ANDROID_HOME') or os.environ.get('ANDROID_SDK_ROOT'))
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--build-tools', help='Override version.json build_tools')
    parser.add_argument('--cache-dir', type=Path, help='Optional trusted local rendering cache')
    signing = parser.add_mutually_exclusive_group()
    signing.add_argument('--unsigned', action='store_true', help='Only produce a zipaligned unsigned APK')
    signing.add_argument('--keystore', type=Path, help='Keystore for local signing; use --unsigned for isolated builds')
    parser.add_argument('--alias', default='sorcery')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'dist')
    args = parser.parse_args()
    if not args.sdk:
        parser.error('Provide --sdk or set ANDROID_HOME or ANDROID_SDK_ROOT')
    sdk = Path(args.sdk).expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()
    version = json.loads((ROOT / 'version.json').read_text(encoding='utf-8'))
    if args.build_tools:
        version['build_tools'] = args.build_tools
    if args.cache_dir:
        args.cache_dir.mkdir(parents=True, exist_ok=True)
    keystore = args.keystore
    release = keystore is not None
    env = {} if args.unsigned else os.environ.copy()
    os.environ.pop('SORCERY_STORE_PASSWORD', None)
    if release:
        keystore = keystore.expanduser().resolve()
        if not keystore.is_file():
            parser.error(f'Release keystore does not exist: {keystore}')
        if not env.get('SORCERY_STORE_PASSWORD'):
            parser.error('Set SORCERY_STORE_PASSWORD for the release keystore')
    elif not args.unsigned:
        env['SORCERY_STORE_PASSWORD'] = 'android'

    tools = sdk / 'build-tools' / version['build_tools']
    android = sdk / f'platforms/android-{version["target_sdk"]}/android.jar'
    for executable in ['javac', 'rsvg-convert'] + ([] if args.unsigned else ['keytool']):
        if not shutil.which(executable):
            parser.error(f'Required executable: {executable}')
    required = ['aapt2', 'd8', 'zipalign'] + ([] if args.unsigned else ['apksigner'])
    for path in [android, *(tools / name for name in required)]:
        if not path.is_file():
            parser.error(f'Required SDK file: {path}')

    run([sys.executable, '-B', 'tools/validate.py'])
    suffix = '-unsigned' if args.unsigned else '' if release else '-debug'
    filename = f'Sorcery_rebirth-{version["name"]}{suffix}.apk'
    if not re.fullmatch(APK_NAME, filename):
        parser.error(f'Invalid version name: {version["name"]!r}')
    with tempfile.TemporaryDirectory(prefix='sorcery-build-') as workspace:
        aligned = build_apk(Path(workspace), sdk, version, max(1, args.jobs), args.cache_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        if args.unsigned:
            with tempfile.TemporaryDirectory(dir=output_dir) as stage:
                candidate = Path(stage) / filename
                shutil.copyfile(aligned, candidate)
                run([tools / 'zipalign', '-c', '-p', '4', candidate])
                publish_verified_apk(candidate, output_dir)
            return
        if not release:
            keystore = development_key(args.alias, env)
        with tempfile.TemporaryDirectory(dir=output_dir, prefix='.sorcery-sign-') as stage:
            signed = Path(stage) / filename
            run([tools / 'apksigner', 'sign', '--ks', keystore, '--ks-key-alias', args.alias,
                 '--ks-pass', 'env:SORCERY_STORE_PASSWORD', '--v1-signing-enabled', 'false',
                 '--v4-signing-enabled', 'false',
                 '--out', signed, aligned], env=env)
            run([tools / 'apksigner', 'verify', '--verbose', '--print-certs', signed])
            publish_verified_apk(signed, output_dir)


if __name__ == '__main__':
    main()
