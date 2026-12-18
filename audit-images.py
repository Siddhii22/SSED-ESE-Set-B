"""Check public Docker Hub manifests without Docker credentials or layer downloads."""
import json
import urllib.request
import hashlib
import sys
from urllib.error import HTTPError


def check(app):
    repo = 'siddhi226/food-' + app
    url = 'https://auth.docker.io/token?service=registry.docker.io&scope=repository:' + repo + ':pull'
    with urllib.request.urlopen(url, timeout=30) as response:
        token = json.load(response)['token']
    headers = {'Authorization': 'Bearer ' + token, 'Accept': ', '.join([
        'application/vnd.oci.image.index.v1+json',
        'application/vnd.oci.image.manifest.v1+json',
        'application/vnd.docker.distribution.manifest.list.v2+json',
        'application/vnd.docker.distribution.manifest.v2+json'])}

    def manifest(ref):
        request = urllib.request.Request('https://registry-1.docker.io/v2/' + repo +
                                         '/manifests/' + ref, headers=headers)
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
            digest = 'sha256:' + hashlib.sha256(raw).hexdigest()
            if digest != response.headers['Docker-Content-Digest']:
                raise ValueError('digest mismatch')
            print(repo, ref, response.status, digest)
            return json.loads(raw)

    index = manifest('q1')
    linux = next(m for m in index['manifests'] if m['platform']['os'] == 'linux'
                 and m['platform']['architecture'] == 'amd64')
    image = manifest(linux['digest'])
    print('linux/amd64 config', image['config']['digest'], 'layers', len(image['layers']))


failed = False
for app in ['frontend', 'backend']:
    try:
        check(app)
    except HTTPError as error:
        print(app, 'HTTP', error.code)
        failed = True
sys.exit(int(failed))
