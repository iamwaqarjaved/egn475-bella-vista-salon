import hashlib
import os
import stat
import tempfile
from pathlib import Path


def database_lock_file(database_path):
    database_path = Path(database_path).expanduser().resolve()
    user_id = os.getuid()
    lock_directory = Path(tempfile.gettempdir()) / f"bella-vista-salon-locks-{user_id}"
    try:
        lock_directory.mkdir(mode=0o700)
    except FileExistsError:
        pass

    directory_info = lock_directory.lstat()
    if not stat.S_ISDIR(directory_info.st_mode) or directory_info.st_uid != user_id:
        raise RuntimeError("The per-user database lock directory is not safe.")
    if stat.S_IMODE(directory_info.st_mode) != 0o700:
        os.chmod(lock_directory, 0o700)

    digest = hashlib.sha256(os.fsencode(database_path)).hexdigest()
    lock_file = lock_directory / f"{digest}.lock"
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(lock_file, flags, 0o600)
    file_info = os.fstat(descriptor)
    if not stat.S_ISREG(file_info.st_mode) or file_info.st_uid != user_id:
        os.close(descriptor)
        raise RuntimeError("The database lock file is not safe.")
    if stat.S_IMODE(file_info.st_mode) != 0o600:
        os.fchmod(descriptor, 0o600)
    return descriptor
