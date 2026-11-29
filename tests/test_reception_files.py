import hashlib
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from churn_pipeline.reception.domain import InvalidInput, SourceChanged, StoredFile
from churn_pipeline.reception.files import FileStore, sha256_file, stable_copy


class FileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "202001.csv"
        self.source.write_bytes(b"numero_de_cliente,valor\n1,10\n")
        self.target = self.root / "attempt" / "original.csv"

    def test_copy_preserves_bytes_and_hash(self):
        record = stable_copy(self.source, self.target)
        self.assertEqual(self.target.read_bytes(), self.source.read_bytes())
        self.assertEqual(record.sha256, hashlib.sha256(self.source.read_bytes()).hexdigest())
        self.assertEqual(record.size_bytes, len(self.source.read_bytes()))
        self.assertEqual(sha256_file(self.target), record.sha256)

    def test_existing_original_is_never_overwritten(self):
        stable_copy(self.source, self.target)
        self.source.write_bytes(b"other")
        with self.assertRaises(FileExistsError):
            stable_copy(self.source, self.target)
        self.assertNotEqual(self.source.read_bytes(), self.target.read_bytes())

    def test_interrupted_copy_never_exposes_partial_file(self):
        def fail(incoming, outgoing, **kwargs):
            outgoing.write(b"partial")
            raise OSError("disk full")
        with patch("churn_pipeline.reception.files.shutil.copyfileobj", side_effect=fail):
            with self.assertRaises(OSError):
                stable_copy(self.source, self.target)
        self.assertFalse(self.target.exists())
        self.assertEqual(list(self.target.parent.iterdir()), [])

    def test_source_modified_during_copy_is_rejected(self):
        copier = shutil.copyfileobj
        def mutate(incoming, outgoing, **kwargs):
            copier(incoming, outgoing, **kwargs)
            with self.source.open("ab") as writer:
                writer.write(b"2,20\n")
        with patch("churn_pipeline.reception.files.shutil.copyfileobj", side_effect=mutate):
            with self.assertRaises(SourceChanged):
                stable_copy(self.source, self.target)
        self.assertFalse(self.target.exists())

    def test_input_is_only_replaced_after_verified_copy(self):
        store = FileStore(self.root / "pipeline")
        record = store.archive(self.source, "a" * 32)
        path = store.expose(record, 202001)
        original = path.read_bytes()
        bad = StoredFile(record.path, "wrong-hash", record.size_bytes)
        with self.assertRaises(SourceChanged):
            store.expose(bad, 202001)
        self.assertEqual(path.read_bytes(), original)

    def test_source_in_input_and_path_traversal_are_rejected(self):
        store = FileStore(self.root / "pipeline")
        store.input_dir.mkdir(parents=True)
        source = store.input_dir / "202001.csv"
        source.write_bytes(b"x")
        with self.assertRaises(InvalidInput):
            store.archive(source, "a" * 32)
        with self.assertRaises(ValueError):
            store.archive(self.source, "../unsafe")

    def test_missing_source_is_not_created(self):
        with self.assertRaises(FileNotFoundError):
            stable_copy(self.root / "missing.csv", self.target)
        self.assertFalse(self.target.exists())

    def test_expose_rejects_invalid_month_before_writing(self):
        store = FileStore(self.root / "pipeline")
        stored = StoredFile(self.source, "hash", 1)
        for month in (202013, "../../escape"):
            with self.subTest(month=month), self.assertRaises(InvalidInput):
                store.expose(stored, month)
        self.assertFalse(store.input_dir.exists())
