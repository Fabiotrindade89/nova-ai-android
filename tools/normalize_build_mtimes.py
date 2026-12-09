"""Set every file and directory mtime in a tree to one fixed epoch.

Chaquopy embeds source mtimes in the .pyc files it packages, so unequal mtimes
between checkouts make the APK differ. Usage:
    python tools/normalize_build_mtimes.py ROOT EPOCH
EPOCH is an integer (use SOURCE_DATE_EPOCH). The .git directory is skipped and
symlinks are never followed.
"""
import os
import sys


def normalize(root, epoch):
    count = 0
    for base, dirs, files in os.walk(root, followlinks=False):
        if base == root and ".git" in dirs:
            dirs.remove(".git")
        for name in files + dirs:
            os.utime(os.path.join(base, name), (epoch, epoch), follow_symlinks=False)
            count += 1
    os.utime(root, (epoch, epoch), follow_symlinks=False)
    return count + 1


def main(argv):
    if len(argv) != 3 or not argv[2].isdigit():
        print(__doc__.strip().splitlines()[-3], file=sys.stderr)
        return 2
    print("normalized %d entries to epoch %s" % (normalize(argv[1], int(argv[2])), argv[2]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
