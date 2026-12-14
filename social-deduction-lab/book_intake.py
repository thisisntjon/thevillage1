"""Keep an author's manuscript intact beside the scene packet used for rehearsal."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile


def manuscript_text(data, suffix):
    if suffix.lower() in (".txt", ".md"):
        encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        return data.decode(encoding)
    if suffix.lower() != ".docx":
        raise ValueError("Supply a Word .docx, Markdown .md, or plain text .txt manuscript.")
    try:
        with ZipFile(BytesIO(data)) as archive:
            document = ElementTree.fromstring(archive.read("word/document.xml"))
    except (BadZipFile, KeyError, ElementTree.ParseError, RuntimeError) as exc:
        raise ValueError("The Word file needs a readable main document.") from exc
    ns = document.tag.partition("}")[0] + "}"
    body = document.find(ns + "body")
    if body is None:
        raise ValueError("The Word file has no main document body.")
    paragraphs = []
    breaks = {ns + "tab": "\t", ns + "br": "\n", ns + "cr": "\n"}

    def walk(node, line=None):
        if node.tag in (ns + "del", ns + "moveFrom", ns + "txbxContent"):
            return
        if node.tag == ns + "p":
            line = []
            for child in node:
                walk(child, line)
            paragraphs.append("".join(line))
        elif line is not None and node.tag == ns + "t":
            line.append(node.text or "")
        elif line is not None and node.tag in breaks:
            line.append(breaks[node.tag])
        else:
            for child in node:
                walk(child, line)

    walk(body)
    return "\n\n".join(paragraphs)


def init_project(source, project, *, title=None, brief=None):
    source, project = Path(source).resolve(strict=True), Path(project).absolute()
    if project.exists() or project.is_symlink():
        raise ValueError("Choose a new project directory. This one already exists.")
    data = source.read_bytes()
    text = manuscript_text(data, source.suffix)
    if not text.strip():
        raise ValueError("The manuscript has no readable body text.")
    if brief is None:
        book = {"version": 1, "title": title or source.stem, "cast": [], "locations": [],
                "facts": [], "scenes": []}
    else:
        from book_sim import validate_book
        book = json.loads(Path(brief).read_text(encoding="utf-8-sig"))
        if title is not None and isinstance(book, dict):
            book["title"] = title
        validate_book(book)
    original = Path("original") / source.name
    manifest = {"version": 1, "original": original.as_posix(), "suppliedPath": str(source),
                "sha256": sha256(data).hexdigest(), "text": "source.txt"}
    project.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=project.parent, prefix=".book-intake-") as temporary:
        staged = Path(temporary) / "project"
        (staged / "original").mkdir(parents=True)
        (staged / original).write_bytes(data)
        (staged / "source.txt").write_bytes(text.encode("utf-8"))
        for name, value in (("source.json", manifest), ("book.json", book)):
            (staged / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
        staged.rename(project)
    return manifest


def verify_source(project):
    project = Path(project).resolve(strict=True)
    manifest = json.loads((project / "source.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or not isinstance(manifest.get("original"), str):
        raise ValueError("The manuscript manifest is incomplete.")
    original = (project / manifest["original"]).resolve(strict=True)
    if original.parent != project / "original" or manifest.get("text") != "source.txt":
        raise ValueError("The manuscript manifest refers to an unexpected project path.")
    data = original.read_bytes()
    if sha256(data).hexdigest() != manifest.get("sha256"):
        raise ValueError("The archived manuscript differs from the original intake.")
    if manuscript_text(data, original.suffix).encode("utf-8") != (project / "source.txt").read_bytes():
        raise ValueError("The reading copy differs from the archived manuscript.")
    return manifest["sha256"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="archive a manuscript and create a book project")
    init.add_argument("source", type=Path)
    init.add_argument("project", type=Path)
    init.add_argument("--title")
    init.add_argument("--brief", type=Path, help="optional prepared book.json scene packet")
    check = commands.add_parser("verify", help="verify the original bytes and extracted reading copy")
    check.add_argument("project", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "verify":
            print("Verified manuscript and reading copy.", verify_source(args.project))
        else:
            init_project(args.source, args.project, title=args.title, brief=args.brief)
            print(f"Manuscript archived in {args.project}.")
            if args.brief is None:
                print("Prepare the cast, world facts, and first scene in book.json before rehearsing.")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Book intake: {exc}\n")


if __name__ == "__main__":
    main()
