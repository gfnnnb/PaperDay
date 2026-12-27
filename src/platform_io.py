"""Small OS adapters shared by the native app and the Windows reader."""
import errno
import os
from pathlib import Path

WINDOWS = os.name == 'nt'


def lock_exclusive(handle):
    """Nonblocking. Closing the caller-owned handle releases the lock."""
    if not WINDOWS:
        import fcntl
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return
    import msvcrt
    # All processes lock the same byte, even for an initially empty file.
    handle.seek(0)
    try:
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError as exc:
        if exc.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
            raise BlockingIOError('File is busy') from exc
        raise


def curl_path():
    if WINDOWS:
        return str(Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'curl.exe')
    return '/usr/bin/curl'


def user_agent(version):
    platform = 'Windows' if WINDOWS else 'macOS'
    return f'PaperDay/{version} ({platform}; research reading app)'


def windows_codex():
    """Find an absolute CLI path. Never invoke npm's batch or PowerShell shim."""
    folders = []
    for entry in os.environ.get('PATH','').split(os.pathsep):
        folder = Path(entry.strip('"'))
        if folder.is_absolute() and folder not in folders:
            folders.append(folder)
    if os.environ.get('APPDATA'):
        folders.append(Path(os.environ['APPDATA'])/'npm')
    folders.extend([Path.home()/'.local/bin', Path.home()/'.codex/bin'])
    for folder in folders:
        executable = folder/'codex.exe'
        if executable.is_file():
            return str(executable)
    for folder in folders:
        script = folder/'node_modules/@openai/codex/bin/codex.js'
        if script.is_file() and windows_node(script):
            return str(script)
    return None


def windows_node(script):
    # npm may install node adjacent to the package or in a separate PATH entry.
    adjacent = Path(script).parents[4]/'node.exe'
    if adjacent.is_file():
        return str(adjacent)
    for entry in os.environ.get('PATH','').split(os.pathsep):
        executable = Path(entry.strip('"'))/'node.exe'
        if executable.is_absolute() and executable.is_file():
            return str(executable)
    return None
