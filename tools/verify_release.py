#!/usr/bin/env python3
"""Verify a Git snapshot or an unsigned/signed APK against its source tree."""
import argparse
import hashlib
import json
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

from artwork import ASSETS, ROOT, check_renderers, digest, helpers, icon_path, packaged_png, require

PACKAGE = 'io.github.user4ooksk.sorceryrebirth'
APK_RES = 'res/drawable-nodpi-v4/'
MANIFEST = 'source-manifest.json'
ARCHIVE = 'source.tar'
MIB = 1024 * 1024


def output(command, **kwargs):
    return subprocess.check_output([str(value) for value in command], **kwargs)


def run(command, **kwargs):
    subprocess.run([str(value) for value in command], check=True, **kwargs)


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True) + '\n').encode()


def safe_path(name):
    path = PurePosixPath(name)
    require(path.parts and not path.is_absolute() and path.as_posix() == name
            and '\\' not in name and '..' not in path.parts and not any(ord(ch) < 32 for ch in name),
            f'Unsafe archive path {name!r}')
    return path


def source_index(ref):
    commit = output(['git', 'rev-parse', '--verify', '--end-of-options', f'{ref}^{{commit}}'], cwd=ROOT).decode().strip()
    entries = {}
    tree = output(['git', 'ls-tree', '-r', '-z', commit], cwd=ROOT)
    require(tree, f'Git commit {commit} has no source files')
    for line in tree.rstrip(b'\0').split(b'\0'):
        metadata, raw_name = line.split(b'\t', 1)
        mode, kind, blob = metadata.decode().split()
        name = raw_name.decode()
        safe_path(name)
        require(kind == 'blob' and mode in {'100644', '100755'}, f'Unsupported Git tree entry {name}: {mode} {kind}')
        entries[name] = (mode, blob)
    return commit, entries


def archive_index(archive, tree):
    files = {}
    algorithm = 'sha1' if all(len(blob) == 40 for _, blob in tree.values()) else 'sha256'
    with tarfile.open(archive, 'r:') as source:
        for member in source:
            safe_path(member.name)
            if member.isdir():
                continue
            require(member.isfile() and member.name in tree and member.name not in files,
                    f'Unexpected source archive entry {member.name}')
            data = source.extractfile(member).read()
            mode, blob = tree[member.name]
            actual = hashlib.new(algorithm, f'blob {len(data)}\0'.encode() + data).hexdigest()
            require(actual == blob and bool(member.mode & 0o111) == (mode == '100755'),
                    f'git archive differs from the commit for {member.name}')
            files[member.name] = {'sha256': hashlib.sha256(data).hexdigest(), 'mode': mode}
    require(files.keys() == tree.keys(), 'git archive omitted tracked files')
    return files


def verify_snapshot(source, manifest):
    expected = manifest['files']
    expected_dirs = {parent.as_posix() for name in expected for parent in safe_path(name).parents}
    paths = set()
    for path in source.rglob('*'):
        name = path.relative_to(source).as_posix()
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            require(name in expected_dirs, f'Unexpected directory in source snapshot: {name}')
            continue
        require(stat.S_ISREG(info.st_mode) and name in expected, f'Unexpected file in source snapshot: {name}')
        require(digest(path) == expected[name]['sha256'], f'Source snapshot digest mismatch: {name}')
        require(bool(info.st_mode & 0o111) == (expected[name]['mode'] == '100755'),
                f'Source snapshot executable bit mismatch: {name}')
        paths.add(name)
    require(paths == expected.keys(), f'Source snapshot missing files: {sorted(expected.keys() - paths)}')


def unpack_source(archive, dest, manifest):
    expected = manifest['files']
    dirs = {parent.as_posix() for name in expected for parent in safe_path(name).parents}
    dest.mkdir()
    seen = set()
    with tarfile.open(fileobj=archive, mode='r|') as tar:
        for member in tar:
            name = member.name
            path = dest / safe_path(name)
            require(name not in seen, f'Duplicate source archive entry {name}')
            seen.add(name)
            if member.isdir():
                require(name in dirs, f'Unexpected source archive directory {name}')
                continue
            require(member.isfile() and name in expected, f'Unexpected source archive entry {name}')
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as stream:
                shutil.copyfileobj(tar.extractfile(member), stream)
            path.chmod(0o755 if member.mode & 0o111 else 0o644)
    verify_snapshot(dest, manifest)


def prepare(ref, workspace):
    commit, tree = source_index(ref)
    archive = workspace / ARCHIVE
    run(['git', 'archive', '--format=tar', f'--output={archive}', commit], cwd=ROOT)
    files = archive_index(archive, tree)
    manifest = {'commit': commit, 'files': files}
    (workspace / MANIFEST).write_bytes(json_bytes(manifest))
    with archive.open('rb') as stream:
        unpack_source(stream, workspace / 'source', manifest)
    return manifest


def read_version(source, previous):
    data = json.loads((source / 'version.json').read_bytes())
    version = {key: data[key] for key in ('name', 'code', 'min_sdk', 'target_sdk', 'build_tools')}
    require(isinstance(version['name'], str) and re.fullmatch(r'[0-9]+(?:\.[0-9]+)+(?:[+-][A-Za-z0-9.-]+)?',
                                                              version['name']), 'Invalid release version name')
    for key in ('code', 'min_sdk', 'target_sdk'):
        require(type(version[key]) is int and version[key] > 0, f'{key} must be a positive integer')
    require(version['min_sdk'] <= version['target_sdk'], 'min_sdk exceeds target_sdk')
    require(re.fullmatch(r'\d+\.\d+\.\d+', version['build_tools']), 'Invalid SDK Build Tools')
    require(type(previous) is int and 0 < previous < version['code'],
            f'versionCode {version["code"]} must be greater than {previous}')
    return version


def unpack_apk(apk, dest):
    with zipfile.ZipFile(apk) as archive:
        entries = archive.infolist()
        require(len(entries) <= 25000, 'APK contains too many archive entries')
        paths = set()
        total = 0
        for entry in entries:
            name = entry.filename.removesuffix('/')
            path = safe_path(name)
            kind = stat.S_IFMT(entry.external_attr >> 16)
            expected_kind = stat.S_IFDIR if entry.is_dir() else stat.S_IFREG
            require(entry.orig_filename == entry.filename and name not in paths
                    and not entry.flag_bits & 1 and kind in (0, expected_kind),
                    f'Duplicate or unsupported APK archive entry {name!r}')
            paths.add(name)
            total += entry.file_size
            require(entry.file_size <= 32 * MIB and total <= 512 * MIB, f'APK extraction limit exceeded at {name}')
            target = dest / path
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as stream, target.open('xb') as output_file:
                shutil.copyfileobj(stream, output_file)
        require({'AndroidManifest.xml', 'classes.dex', 'resources.arsc'} <= paths,
                'APK is missing AndroidManifest.xml, classes.dex or resources.arsc')
    return {'entries': len(paths), 'uncompressed_bytes': total}


def verify_payload(source, extracted, jobs):
    originals = sorted((source / 'artwork/original').glob('*.png'))
    baseline = json.loads((source / 'catalog/original-manifest.json').read_bytes())
    require(len(originals) == len(baseline) == 1683, 'Original resource count changed')
    catalog = json.loads((source / 'catalog/icons.json').read_bytes())
    icons = [icon_path(source, item) for item in catalog]
    paths = originals + icons + helpers(source)
    names = {file.stem for file in paths}
    require(len(paths) == len(names), 'Duplicate drawable names')
    expected = {APK_RES + name + '.png' for name in names}
    expected.update('assets/' + name for name in ASSETS)
    expected.update(('AndroidManifest.xml', 'classes.dex', 'resources.arsc', 'res/xml/appfilter.xml', 'res/xml/drawable.xml'))
    actual = {p.relative_to(extracted).as_posix() for p in extracted.rglob('*') if p.is_file()}
    require(actual == expected, f'Unexpected or missing APK entries: {sorted(actual ^ expected)}')
    for name, path in ASSETS.items():
        require(digest(extracted / 'assets' / name) == digest(source / path), f'Packaged asset differs: {name}')

    def verify_icon(path):
        apk_file = extracted / APK_RES / (path.stem + '.png')
        if path.parent.name == 'original':
            require(digest(apk_file) == digest(path) == baseline[path.name], f'Original PNG differs: {path.name}')
        else:
            require(apk_file.read_bytes() == packaged_png(path), f'Render mismatch: {path.name}')

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        list(pool.map(verify_icon, paths))
    return dict(original_pngs=len(originals), rebirth_pngs=len(icons), helpers=len(helpers(source)),
                assets=sorted(ASSETS), drawables=len(names))


def compiled_xml(aapt, apk, name):
    text = output([aapt, 'dump', 'xmltree', '--file', name, apk], text=True)
    rows = []
    for line in text.splitlines():
        tag = re.fullmatch(r'( *)E: ([\w-]+) \(line=\d+\)', line)
        if tag:
            rows.append((len(tag[1]), tag[2], {}))
        elif line.strip().startswith('A: '):
            key, value = line.strip()[3:].split('=', 1)
            key = key.split('(')[0].split(':')[-1]
            value = value.partition(' (Raw: ')[0].strip('"')
            require(rows and key not in rows[-1][2], f'Duplicate XML attribute: {key}')
            rows[-1][2][key] = value
        else:
            require(line.strip().startswith('N: '), f'Unexpected binary XML: {line}')
    return rows


def verify_android(source, apk, tools, version):
    run([tools / 'zipalign', '-c', '-p', '4', apk])
    aapt = tools / 'aapt2'
    for name in ('appfilter.xml', 'drawable.xml'):
        compiled = compiled_xml(aapt, apk, 'res/xml/' + name)
        root = ET.parse(source / 'app/res/xml' / name).getroot()
        expected = [(0, root.tag, {})]
        for node in root:
            attrs = dict(node.attrib)
            if node.tag == 'scale':
                attrs['factor'] = str(float(attrs['factor']))
            expected.append((4, node.tag, attrs))
        require(compiled == expected, f'Compiled {name} differs from source')

    manifest = compiled_xml(aapt, apk, 'AndroidManifest.xml')
    by_tag = {}
    for _, tag, attrs in manifest:
        require(tag in ('manifest', 'uses-sdk', 'application', 'activity', 'intent-filter', 'action', 'category'),
                f'Unexpected component or permission in manifest: {tag}')
        by_tag.setdefault(tag, []).append(attrs)
    for tag in ('manifest', 'application', 'activity', 'uses-sdk'):
        require(len(by_tag.get(tag, [])) == 1, f'Expected one {tag}')
    meta, sdk = by_tag['manifest'][0], by_tag['uses-sdk'][0]
    require(meta['package'] == PACKAGE and meta['versionName'] == version['name']
            and int(meta['versionCode']) == version['code'], 'Incorrect package or version')
    require(int(sdk['minSdkVersion']) == version['min_sdk'] and int(sdk['targetSdkVersion']) == version['target_sdk'],
            'Incorrect SDK range')
    activity = by_tag['activity'][0]
    require(by_tag['application'][0]['allowBackup'] == 'false' and activity['exported'] == 'true'
            and activity['name'] == '.MainActivity' and int(activity['configChanges'], 0) == 0xd80,
            'Backup, entry point, or configuration handling changed')
    original = ET.parse(source / 'app/AndroidManifest.xml').find('application/activity')
    intents = [(node.tag, node.get('{http://schemas.android.com/apk/res/android}name')) for node in original.iter()
               if node is not original]
    require(intents == [(tag, attrs.get('name')) for _, tag, attrs in manifest if tag in
                         ('intent-filter', 'action', 'category')], 'Launcher intent filters differ')
    resources = output([aapt, 'dump', 'resources', apk], text=True)
    entries = re.findall(r'^    resource (0x[\da-f]+) drawable/(\w+)\n([^\n]+)', resources, re.M)
    ids = {name: identifier for identifier, name, _ in entries}
    aliases = json.loads((source / 'catalog/mapping-overrides.json').read_bytes())['resource_aliases']
    with zipfile.ZipFile(apk) as archive:
        files = {Path(name).stem for name in archive.namelist() if name.startswith(APK_RES)}
    require(len(entries) == len(ids) and ids.keys() == files | aliases.keys(), 'Unexpected drawable resource table')
    for _, name, description in entries:
        if name in aliases:
            target = aliases[name]
            require(description.split() == ['()', '@drawable/' + target] or
                    description.split() == ['()', '@' + ids[target]], f'Compiled alias mismatch: {name}')
        else:
            require(f'(file) {APK_RES}{name}.png ' in description, f'Incorrect resource path: {name}')
    return dict(permissions=0, exported=['.MainActivity'], aliases=aliases, compiled_xml=True, aligned=True)


def signature(apk, tools, certificate):
    text = output([tools / 'apksigner', 'verify', '--verbose', '--print-certs', apk], text=True)
    certificates = re.findall(r'^.*?certificate SHA-256 digest: ([0-9a-fA-F]{64})$', text, re.M)
    require(re.findall(r'^Number of signers: (\d+)$', text, re.M) == ['1'] and
            {value.lower() for value in certificates} == {certificate.lower()}, 'Unexpected signer')
    schemes = re.findall(r'^Verified using (v[\d.]+) scheme.*: true$', text, re.M)
    require({'v2', 'v3'} <= set(schemes), 'Both APK v2 and v3 signatures are required')
    return dict(certificate_sha256=certificate, schemes=schemes, signers=1)


def verify_apk(source, apk, sdk, jobs, previous, certificate=None, scanner=None):
    version = read_version(source, previous)
    tools = sdk / 'build-tools' / version['build_tools']
    sha256 = digest(apk)
    report = dict(version=version, package=PACKAGE, sha256=sha256, bytes=apk.stat().st_size,
                  renderers=check_renderers(source))
    if certificate:
        report['signature'] = signature(apk, tools, certificate)
    else:
        with zipfile.ZipFile(apk) as archive, apk.open('rb') as stream:
            stream.seek(archive.start_dir - 16)
            require(stream.read(16) != b'APK Sig Block 42', 'Expected an unsigned APK')
    with tempfile.TemporaryDirectory() as directory:
        extracted = Path(directory)
        report['archive'] = unpack_apk(apk, extracted)
        report['payload'] = verify_payload(source, extracted, jobs)
        report['android'] = verify_android(source, apk, tools, version)
        if scanner:
            scanner(extracted)
    require(digest(apk) == sha256, 'APK changed during verification')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apk', type=Path)
    parser.add_argument('--sdk', type=Path)
    parser.add_argument('--jobs', type=int, default=3)
    parser.add_argument('--prev-version-code', type=int, required=True)
    parser.add_argument('--manifest', type=Path, help='Independent Git snapshot inventory')
    parser.add_argument('--report', type=Path)
    signing = parser.add_mutually_exclusive_group()
    signing.add_argument('--unsigned', action='store_true')
    signing.add_argument('--certificate-sha256')
    args = parser.parse_args()
    require(args.manifest or args.apk, 'Specify a source manifest or APK')
    report = dict(version=read_version(ROOT, args.prev_version_code))
    if args.manifest:
        manifest = json.loads(args.manifest.read_bytes())
        verify_snapshot(ROOT, manifest)
        report['commit'] = manifest['commit']
    if args.apk:
        require(args.sdk and (args.unsigned or args.certificate_sha256), 'Specify SDK and signing state')
        report.update(verify_apk(ROOT, args.apk, args.sdk, args.jobs, args.prev_version_code, args.certificate_sha256))
    if args.report:
        args.report.write_bytes(json_bytes(report))
    else:
        print(json_bytes(report).decode(), end='')


if __name__ == '__main__':
    main()
