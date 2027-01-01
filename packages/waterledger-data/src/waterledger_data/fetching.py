"""Saving a download to the cache: asked again while a service is busy or down, and never left half written, so a cache kept after a failed build holds only whole files.

    save(url, path)                     a public source's file, fetched once
    save(url, path, raw_key=KEY)        the same, with the private raw store (waterledger_data.r2) as a copy: R2's copy is used before
                                        asking the source, and a fresh download is saved there
    verified(path, sha256, fetch)       a file a manifest names with its checksum (snapshots, methods inputs): the cached copy if it
                                        matches, else fetch(part) writes it and it is checked before it takes the path
"""
import hashlib, http.client, json, os, time, urllib.error, urllib.request


class ChecksumMismatch(ValueError):
    """A fetched file is not the one its manifest names."""


def sha256(path):
    """The file's sha256, read in 1 MiB blocks (methods inputs run to hundreds of MB)."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def verified(path, sha, fetch):
    """`path`, holding the file whose checksum is `sha`. A cached copy that matches is used as it is; otherwise `fetch(part)` writes the
    file to `part` (beside `path`, named for the process), which takes the path only once its checksum matches, so the cache never holds a file the manifest
    doesn't name. ChecksumMismatch when it doesn't match (the part is removed)."""
    if os.path.exists(path) and sha256(path) == sha:
        return path
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    part = f"{path}.{os.getpid()}.part"              # one a process, so two runs fetching the same file don't write into each other
    try:
        fetch(part)
        got = sha256(part)
        if got != sha:
            raise ChecksumMismatch(f"{os.path.basename(path)}: sha256 {got[:12]}... is not the manifest's {sha[:12]}...")
        os.replace(part, path)
    finally:
        if os.path.exists(part):
            os.remove(part)
    return path


def _usable(data, path):
    """An error page can come back as a 200: it mustn't be kept as if it were the data."""
    if not data:
        raise ValueError(f"empty answer for {path}")
    if path.endswith(".json"):
        json.loads(data)
    elif data.lstrip()[:1] == b"<":
        raise ValueError(f"a web page instead of the data for {path}")


def save(url, path, timeout=300, tries=8, wait=30, check=None, raw_key=None):
    """Download `url` to `path`, unless it is already there. Waits between tries double up to 5 minutes, about 20 minutes in all. A 4xx other than 429 won't change, so it isn't asked again.
    `check(data)` is false for an answer that isn't the data. With `raw_key`, and the raw store turned on (waterledger_data.r2.from_env),
    R2's copy at that key is used before the source is asked (a source that refuses a machine, as EIA does some, then needs no answer),
    and a file the source gives is saved there; with the store off this is the plain download."""
    if os.path.exists(path):
        return path
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    store = None
    if raw_key:
        from waterledger_data import r2
        store = r2.from_env()
        if store and store.get(raw_key, path):
            return path
    _download(url, path, timeout, tries, wait, check)
    if store:
        store.put(raw_key, path)                     # a failure warns and keeps the local file
    return path


def _download(url, path, timeout, tries, wait, check):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "waterledger"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
            _usable(data, path)
            if check and not check(data):
                raise ValueError(f"not the expected data for {path}")
            with open(path + ".part", "wb") as f:
                f.write(data)
            os.replace(path + ".part", path)
            return path
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429 or attempt == tries - 1:
                raise
        except (OSError, http.client.HTTPException, ValueError):
            if attempt == tries - 1:
                raise
        time.sleep(min(wait * 2 ** attempt, 300))
