"""Self-contained templates. Validate before publishing or replacing any directory."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import NamedTemporaryFile, mkdtemp
from zipfile import ZipFile, BadZipFile, ZIP_STORED

from .contracts import encode

VALID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,154}\.json")
STAMP = r"\d{4}-\d\d-\d\d\.\d\d-\d\d-\d\d-"
SID = re.compile(STAMP + r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,154}")
MAX_FILE = 128 * 1024**2
MAX_BUNDLE = 256 * 1024**2
MIME = {"jpg":"image/jpeg", "jpeg":"image/jpeg", "webp":"image/webp", "png":"image/png",
        "pdf":"application/pdf", "mp4":"video/mp4", "webm":"video/webm"}


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return sha256(data).hexdigest()


def decode(raw):
    def pairs(rows):
        ensure(len(dict(rows)) == len(rows), "Duplisert felt")
        return dict(rows)
    try:
        obj = json.loads(raw.decode("utf8"), object_pairs_hook=pairs)
        encode(obj)
        return obj
    except (RecursionError, UnicodeError, ValueError) as exc:
        raise ValueError("Ugyldig eller tvetydig JSON") from exc


def sync(folder):
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic(path, data, *, replace=True):
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
            handle.close()
            if replace:
                os.replace(temp, path)
            else:
                os.link(temp, path)
                temp.unlink()
            sync(path.parent)
        finally:
            temp.unlink(missing_ok=True)


def directory(path, create=False):
    ensure(not path.is_symlink(), f"Ugyldig mappe {path.name}")
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    ensure(path.is_dir(), f"Mangler mappe {path.name}")
    return path


def read_file(path, limit=MAX_FILE):
    ensure(not path.is_symlink() and path.is_file(), f"Mangler gyldig fil {path.name}")
    ensure(path.stat().st_size <= limit, f"For stor fil {path.name}")
    return path.read_bytes()


def media_name(name):
    ensure(isinstance(name, str) and len(name.encode()) <= 220 and
           re.fullmatch(r'[\w][\w .()\-]*\.(?:jpg|jpeg|png|webp|pdf|mp4|webm)', name, re.I),
           f"Ugyldig vedleggsnavn {name}")
    return name.rsplit(".", 1)[1].lower()


def media(name, raw):
    ext = media_name(name)
    ensure(0 < len(raw) <= MAX_FILE, f"Tom eller for stor fil {name}")
    signatures = {"jpg": b"\xff\xd8\xff", "jpeg": b"\xff\xd8\xff", "png": b"\x89PNG\r\n\x1a\n",
                  "webp": b"RIFF", "webm": b"\x1aE\xdf\xa3", "pdf": b"%PDF-", "mp4": b""}
    ensure(raw.startswith(signatures[ext]) and (ext != "webp" or raw[8:12] == b"WEBP")
           and (ext != "mp4" or raw[4:8] == b"ftyp"), f"Filtype stemmer ikke for {name}")
    return sha(raw)


def base_plan(plan):
    """Validate v2 additions and return a detached v1 document for the existing brewing rules."""
    copy = decode(encode(plan))
    ensure(type(copy) is dict and copy.get("schema_version") == "2.0", "Ukjent templateversjon")
    from .versions import validate_identity
    validate_identity(copy)
    files = copy.pop("files", None)
    ensure(type(files) is dict and len(files) <= 256, "Ugyldig filliste")
    used = set()
    for name, digest in files.items():
        media_name(name)
        ensure(isinstance(digest, str) and re.fullmatch("[a-f0-9]{64}", digest), "Feil kontrollsum")
    ensure(len({n.casefold() for n in files}) == len(files), "Tvetydige vedleggsnavn")
    for phase in copy["phases"]:
        for row in [phase, *phase["items"]]:
            if "procedure" not in row:
                continue
            p = row.pop("procedure")
            ensure(type(p) is dict and set(p) == {"title", "steps", "attachments"}
                   and type(p["steps"]) is list and type(p["attachments"]) is list
                   and (p["steps"] or p["attachments"]) and
                   all(type(v) is str and v.strip() for v in [p["title"], *p["steps"]]),
                   "Kontroller tittel, trinn og vedlegg i prosedyren")
            names = p["attachments"]
            ensure(all(type(n) is str and n in files for n in names) and len(set(names)) == len(names),
                   "Ukjent eller duplisert vedlegg")
            used.update(names)
    ensure(used == set(files), "Filer uten prosedyre må avklares før lagring")
    copy["schema_version"] = "1.0"
    return encode(copy)


def check_media(path, digest, contracts):
    """Avoid rereading unchanged videos on every phase transition. Recheck on file change."""
    ensure(not path.is_symlink() and path.is_file(), f"Mangler gyldig fil {path.name}")
    info = path.stat()
    key = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    cache = vars(contracts).setdefault("_checked_media", {})
    if cache.get(path) != (key, digest):
        ensure(media(path.name, read_file(path)) == digest, f"Ugyldig vedlegg {path.name}")
        if len(cache) >= 4096:
            cache.pop(next(iter(cache)))
        cache[path] = (key, digest)
    return info.st_size


def checked(folder, name, contracts):
    from .editor import validate
    directory(folder)
    ensure(VALID.fullmatch(name), "Ugyldig filnavn")
    path = folder / name
    raw = read_file(path, 5242880)
    plan, warnings = validate(contracts, raw)
    files = plan.get("files", {})
    total = len(raw)
    for file, digest in files.items():
        p = folder / file
        total += check_media(p, digest, contracts)
        ensure(total <= MAX_BUNDLE, "For stor template med vedlegg")
    ensure({p.name for p in folder.iterdir()} == {name, *files}, "Uregistrerte filer i " + folder.name)
    return plan, warnings, sha(raw), path.stat().st_mtime_ns // 1000000


def pack(folder, comment=b""):
    directory(folder)
    output = BytesIO()
    with ZipFile(output, "w", ZIP_STORED) as z:
        z.comment = comment
        for p in sorted(folder.iterdir()):
            z.writestr(p.name, read_file(p))
    return output.getvalue()


def unpack(data, contracts):
    from .editor import validate
    entries = {}
    try:
        with ZipFile(BytesIO(data)) as z:
            items = z.infolist()
            ensure(1 <= len(items) <= 257 and sum(i.file_size for i in items) <= MAX_BUNDLE,
                   "For stor ZIP")
            for i in items:
                n = i.filename
                ensure(n == i.orig_filename and i.file_size <= MAX_FILE and not i.flag_bits & 1
                       and (i.external_attr >> 16) & 0o170000 in (0, 0o100000)
                       and n.casefold() not in {k.casefold() for k in entries}, "Ugyldig ZIP-innhold")
                if not VALID.fullmatch(n):
                    media_name(n)
                entries[n] = z.read(i)
    except (BadZipFile, RuntimeError, EOFError, NotImplementedError) as exc:
        raise ValueError("Uleselig ZIP") from exc
    names = [n for n in entries if VALID.fullmatch(n)]
    ensure(len(names) == 1, "Forventet én template i ZIP")
    name = names[0]
    plan, _ = validate(contracts, entries.pop(name))
    ensure(set(entries) == set(plan.get("files", {})), "Manglende eller ukjente vedlegg i ZIP")
    for n, data in entries.items():
        ensure(media(n, data) == plan["files"][n], f"Feil kontrollsum for {n}")
    return name, plan, entries


def space(folder, size):
    ensure(shutil.disk_usage(folder).free >= size + 1048576, "For lite diskplass til trygg lagring")


class Bundles:
    def folder(self, name):
        ensure(isinstance(name, str) and VALID.fullmatch(name), "Ugyldig templatenavn")
        return directory(self.templates) / name[:-5]

    def read_template(self, name):
        return checked(self.folder(name), name, self.contracts)

    def verify(self, name, digest):
        ensure(self.read_template(name)[2] == digest, "Valgt templatefil er endret på disk")
        return self.folder(name) / name

    def install(self, name, digest, plan, now, attachments=None, *, source=None, why="Lagring", repair=False):
        """Transaction under controller lock. An interrupted swap leaves a recognizable predecessor."""
        from .versions import inspect_folder
        source = source or name
        folder, target = self.folder(source), self.folder(name)
        if digest is None or source != name:
            ensure(not any(p.name.casefold()==target.name.casefold() for p in self.templates.iterdir()),
                   "Navnet er i bruk")
        old = folder.with_name(".previous-" + folder.name)
        ensure(not old.exists() and not old.is_symlink(), "Fullfør avbrutt mappebytte først")
        def verify():
            if repair:
                ensure(inspect_folder(self,source)[0]["token"]==digest, "Mappen er endret. Last inn på nytt.")
            else:
                self.verify(source, digest)
        if digest is not None:
            verify()
        stage = Path(mkdtemp(prefix=".new-", dir=self.templates))
        try:
            if plan is not None:
                raw = json.dumps(plan, indent=2, ensure_ascii=False, allow_nan=False).encode() + b"\n"
                space(stage, len(raw) + sum(map(len, (attachments or {}).values())))
                atomic(stage / name, raw)
                for file in plan.get("files", {}):
                    media_name(file)
                    data = (attachments or {}).get(file)
                    if data is None:
                        data = read_file(folder / file)
                    atomic(stage / file, data)
                checked(stage, name, self.contracts)
            if digest is not None:
                row, _ = inspect_folder(self,source)
                row.update(why=why, archived=now)
                for key in ("actual","expected","sizes","token"):
                    del row[key]
                comment = encode(row)
                ensure(len(comment)<=65535,"For mange avvik i mappen")
                original = pack(folder,comment)
                space(self.backups, len(original))
                backup = directory(self.backups) / f"{self.stamp(now)}-{folder.name}.zip"
                ensure(not backup.exists(), "En versjon er arkivert dette sekundet. Prøv igjen.")
                atomic(backup, original, replace=False)
                saved = read_file(backup, MAX_BUNDLE + 1048576)
                ensure(saved == original, "Kontroll av arkivert versjon feilet")
                if repair:
                    with ZipFile(BytesIO(saved)) as z:
                        ensure(z.testzip() is None and z.comment==comment, "Feil i arkivert versjon")
                else:
                    unpack(saved, self.contracts)
                verify()
                folder.rename(old)
                sync(self.templates)
            try:
                if plan is not None:
                    ensure(not target.exists() and not target.is_symlink(),"Målet finnes")
                    stage.rename(target)
                    sync(self.templates)
            except (OSError, ValueError):
                if old.exists() and not folder.exists():
                    old.rename(folder)
                    sync(self.templates)
                raise
            if old.exists():
                shutil.rmtree(old)
                sync(self.templates)
        finally:
            if stage.exists():
                shutil.rmtree(stage)

    def save(self, name, digest, plan, now):
        from .versions import versioned, meta
        old, _, _, saved = self.read_template(name)
        self.verify(name,digest)
        if plan != old:
            self.install(name, digest, versioned(self,plan,now,meta(self,name,old,saved)), now)
        return self.read_template(name)[2:]
