"""Prepare the optional local desktop renderer from a pinned, cached npm archive."""
from base64 import b64encode
from hashlib import sha512
from pathlib import Path
import shutil
import subprocess
from tarfile import open as tar_open
from tempfile import TemporaryDirectory

from build import OUT

VERSION = '0.180.0'
INTEGRITY = 'o+qycAMZrh+TsE01GqWUxUIKR1AL0S8pq7zDkYOQw8GqfX8b8VoCKYUoHbhiX5j+7hr8XsuHDVU6+gkQJQKg9w=='
VENDOR = OUT / 'three'
PARTS = ('build/three.module.min.js', 'build/three.core.min.js',
         'examples/jsm/controls/OrbitControls.js', 'LICENSE')


def prepare():
    VENDOR.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=OUT) as tmp:
        subprocess.run([shutil.which('npm.cmd') or shutil.which('npm'), 'pack', '--loglevel=error',
                        '--offline', '--ignore-scripts', f'https://registry.npmjs.org/three/-/three-{VERSION}.tgz'], cwd=tmp, check=True)
        path = Path(tmp)/('three-'+VERSION+'.tgz')
        if b64encode(sha512(path.read_bytes()).digest()).decode() != INTEGRITY:
            raise ValueError('Three.js archive integrity mismatch')
        with tar_open(path) as package:
            for part in PARTS:
                data = package.extractfile('package/'+part).read()
                if part.endswith('OrbitControls.js'):
                    data = data.replace(b"from 'three'", b"from './three.module.min.js'")
                (VENDOR/Path(part).name).write_bytes(data)
                print(Path(part).name,len(data))


if __name__=='__main__':
    prepare()
