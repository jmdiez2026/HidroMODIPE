"""Explicit, user-approved updates. No credentials in the plugin or its settings.
Public GitHub releases use HTTPS; private releases can use the user's GitHub CLI
session, or a ZIP downloaded in the authenticated browser. No automatic execution.
"""
from configparser import ConfigParser
from pathlib import Path, PurePosixPath
import json
import re
import shutil
import stat
import subprocess
import tempfile
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from zipfile import ZipFile

REPO = 'jmdiez2026/HidroMODIPE'
RELEASES_URL = f'https://github.com/{REPO}/releases'
ROOT = Path(__file__).parent
MAX_BYTES = 100 * 1024 * 1024


def version_tuple(value):
    m = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)', str(value).strip())
    if not m:
        raise ValueError(f'Versión no compatible: {value}. Se requiere X.Y.Z.')
    return tuple(map(int, m.groups()))


def installed_version():
    c = ConfigParser(interpolation=None)
    c.read(ROOT / 'metadata.txt', encoding='utf-8')
    return c['general']['version']


def asset_names(version):
    suffix = '_'.join(map(str, version_tuple(version))) + '.zip'
    return ('HidroMODIPE_' + suffix, 'MODIPE_SIG_' + suffix)


def release_info(payload):
    """Normalize release data and select only the expected installable asset."""
    tag = payload.get('tag_name') or payload.get('tagName')
    ver = '.'.join(map(str, version_tuple(tag)))
    for asset in payload.get('assets', []):
        if asset.get('name') in asset_names(ver):
            return {'version': ver, 'tag': tag, 'name': asset['name']}
    raise ValueError('La versión no incluye un ZIP instalable de HidroMODIPÉ. No use el ZIP automático del código fuente.')


def _gh(*args, timeout=30):
    exe = shutil.which('gh')
    if not exe:
        raise RuntimeError('GitHub CLI (gh) no está instalado o no figura en PATH.')
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    p = subprocess.run([exe, *args], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, creationflags=flags)
    if p.returncode:
        raise RuntimeError('GitHub CLI no pudo acceder al repositorio o a sus publicaciones. Compruebe gh auth status y los permisos.')
    return p.stdout


def latest_release():
    """Return release metadata plus transport. No credentials are requested."""
    if shutil.which('gh'):
        try:
            data = json.loads(_gh('release', 'view', '--repo', REPO, '--json', 'tagName,assets', timeout=15))
            return dict(release_info(data), transport='gh')
        except (RuntimeError, ValueError, subprocess.TimeoutExpired):
            pass
    req = Request(f'https://api.github.com/repos/{REPO}/releases/latest', headers={'Accept':'application/vnd.github+json','User-Agent':'HidroMODIPE-updater'})
    try:
        with urlopen(req, timeout=12) as response:
            data = json.load(response)
    except HTTPError as exc:
        if exc.code in (401, 403, 404):
            raise RuntimeError('No hay una publicación accesible. Si el repositorio es privado, inicie sesión en GitHub CLI (gh auth login) o abra las publicaciones en el navegador y descargue el ZIP.') from exc
        raise
    return dict(release_info(data), transport='https')


def validate_zip(path, current=None, expected=None):
    """Reject wrong plugin, unsafe paths, symlinks, oversized and old packages."""
    path = Path(path)
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError('ZIP inexistente o demasiado grande.')
    with ZipFile(path) as z:
        infos = z.infolist()
        if not infos or len(infos) > 5000 or sum(i.file_size for i in infos) > MAX_BYTES:
            raise ValueError('Contenido ZIP vacío o excesivo.')
        names = set()
        for info in infos:
            n = info.filename
            p = PurePosixPath(n)
            if ('\\' in n or p.is_absolute() or '..' in p.parts or not p.parts or
                p.parts[0] != 'modipe_sig' or ':' in n or n in names or
                stat.S_ISLNK(info.external_attr >> 16) or info.flag_bits & 1):
                raise ValueError('Estructura ZIP no segura o no corresponde a HidroMODIPÉ.')
            names.add(n)
        if not {'modipe_sig/metadata.txt','modipe_sig/__init__.py','modipe_sig/plugin.py'} <= names:
            raise ValueError('No es un ZIP instalable de HidroMODIPÉ.')
        if z.getinfo('modipe_sig/metadata.txt').file_size > 65536:
            raise ValueError('Metadatos excesivos.')
        c = ConfigParser(interpolation=None)
        c.read_string(z.read('modipe_sig/metadata.txt').decode('utf-8-sig'))
        version = c['general']['version']
        if expected is not None and version_tuple(version) != version_tuple(expected):
            raise ValueError('La versión del ZIP no coincide con la publicación.')
        if current is not None and version_tuple(version) <= version_tuple(current):
            raise ValueError(f'El ZIP ({version}) no es posterior a la versión instalada ({current}).')
        if z.testzip() is not None:
            raise ValueError('ZIP dañado.')
        return version


def download_release(release, destination):
    """Download to a fresh temporary directory, validate, return the ZIP path."""
    version, tag, name = release['version'], release['tag'], release['name']
    if version_tuple(tag) != version_tuple(version) or name not in asset_names(version):
        raise ValueError('Nombre o etiqueta de publicación no válidos.')
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / name
    if path.exists():
        raise FileExistsError(str(path))
    if release['transport'] == 'gh':
        _gh('release','download',tag,'--repo',REPO,'--pattern',name,'--dir',str(destination),timeout=120)
    else:
        url = f'https://github.com/{REPO}/releases/download/{tag}/{name}'
        req = Request(url, headers={'User-Agent':'HidroMODIPE-updater'})
        with urlopen(req, timeout=30) as r, path.open('xb') as f:
            total = 0
            while True:
                chunk = r.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_BYTES:
                    raise ValueError('Descarga demasiado grande.')
                f.write(chunk)
    validate_zip(path, installed_version(), version)
    return path
