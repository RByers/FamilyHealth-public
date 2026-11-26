"""Keep a person's raw files read-only on argus's protected drive (DATA.md, "How it's stored").

A person's files go under the account that owns their repository, whichever account adds them:
`sam-health` for Sam. That account's directories may be shared with a group the adding
account is in (argus-config dataretention.md, "Adding a user"); the adder can then write them
through the group but not chmod them, so only directories it owns are unlocked and locked again.

Standard library only; contacts no hosts. Imported by the records-import and
health-connect-import skills.
"""
import os
import shutil
import stat

BASE = "/protected/permanent"


def account(person):
    """The account that owns people/<person>'s repository (FamilyHealth-<person>)."""
    return person.lower() + "-health"


def root(person, base=None):
    """The FamilyHealth folder on the protected drive that holds person's files."""
    home = os.path.join(base or BASE, account(person))
    if not os.path.isdir(home):
        raise ValueError(f"{home} is missing or unreadable: {person}'s files go under the account "
                         f"that owns their repository (DATA.md)")
    return os.path.join(home, "projects", "FamilyHealth")


def lock(mode):
    """Directory mode with writing switched off, except a shared (setgid) directory's group write."""
    off = 0o200 if mode & stat.S_ISGID else 0o222
    return stat.S_IMODE(mode) & ~off


def keep(src, target_dir, name, uid=None):
    """Copy src read-only to target_dir/name, leaving the directory read-only. Returns the path."""
    uid = os.getuid() if uid is None else uid
    os.makedirs(target_dir, exist_ok=True)
    st = os.stat(target_dir)
    mine = st.st_uid == uid
    if mine:
        os.chmod(target_dir, stat.S_IMODE(st.st_mode) | 0o200)
    elif not os.access(target_dir, os.W_OK):
        raise ValueError(f"{target_dir}: can't write it, and it belongs to another account")
    target = os.path.join(target_dir, name)
    try:
        if os.path.lexists(target):
            raise ValueError(f"{target} already exists; not overwriting")
        shutil.copy2(src, target)
        os.chmod(target, 0o444)
    finally:
        if mine:
            os.chmod(target_dir, lock(os.stat(target_dir).st_mode))
    return target
