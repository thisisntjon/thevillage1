from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from book_intake import init_project, verify_source


class ManuscriptIntakeTests(unittest.TestCase):
    def test_text_bytes_survive_intake_and_existing_project_is_protected(self):
        original = b"\xef\xbb\xbfScene one\r\n\r\nA hand on the latch.\r\n"
        with TemporaryDirectory() as name:
            root = Path(name)
            source, project = root / "Draft.md", root / "books" / "first"
            source.write_bytes(original)
            manifest = init_project(source, project, title="At the Latch")
            self.assertEqual((project / manifest["original"]).read_bytes(), original)
            self.assertEqual((project / "source.txt").read_bytes(), original[3:])
            self.assertEqual(json.loads((project / "book.json").read_bytes())["title"], "At the Latch")
            with self.assertRaisesRegex(ValueError, "already exists"):
                init_project(source, project)
            self.assertEqual(source.read_bytes(), original)
            source.unlink()
            self.assertEqual(verify_source(project), manifest["sha256"])
            (project / "source.txt").write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "reading copy"):
                verify_source(project)

    def test_word_body_includes_table_paragraphs_and_excludes_deleted_text(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            source, project = root / "Novel.docx", root / "novel"
            buffer = BytesIO()
            with ZipFile(buffer, "w") as archive:
                archive.writestr("word/document.xml", """
                    <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
                      <w:body><w:p><w:r><w:t>Cinder</w:t><w:tab/><w:t>House</w:t></w:r>
                      <w:del><w:r><w:delText>Struck out</w:delText></w:r></w:del></w:p>
                      <w:tbl><w:tr><w:tc><w:p><w:r><w:t>One key.</w:t><w:br/><w:t>Two doors.</w:t>
                      </w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>""")
            source.write_bytes(buffer.getvalue())
            manifest = init_project(source, project)
            self.assertEqual((project / "source.txt").read_text(encoding="utf-8"),
                             "Cinder\tHouse\n\nOne key.\nTwo doors.")
            self.assertEqual((project / manifest["original"]).read_bytes(), buffer.getvalue())
            self.assertEqual(verify_source(project), manifest["sha256"])

    def test_unreadable_source_or_invalid_packet_creates_no_project(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            source, project = root / "Broken.docx", root / "pending"
            source.write_bytes(b"not a Word file")
            with self.assertRaises(ValueError):
                init_project(source, project)
            self.assertFalse(project.exists())
            source = root / "Novel.txt"
            source.write_text("The bell rang.", encoding="utf-8")
            packet = root / "invalid.json"
            packet.write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                init_project(source, project, brief=packet)
            self.assertFalse(project.exists())
