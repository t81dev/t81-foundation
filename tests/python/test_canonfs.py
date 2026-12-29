"""Exercise the CanonFS driver bindings of the installed SDK."""

from pathlib import Path
import tempfile
import unittest

import t81


class CanonFSTest(unittest.TestCase):
    def test_in_memory_driver(self):
        driver = t81.make_in_memory_driver()
        data = b"Hello T81 CanonFS!"
        ref = driver.write_object(t81.ObjectType.RawBlock, data)
        self.assertEqual(len(ref.hash_bytes), 32)
        self.assertEqual(t81.CanonRef.from_hex(ref.hex()), ref)
        self.assertEqual(driver.read_object_bytes(ref), data)

    def test_persistent_driver(self):
        data = b"Persistent Data"
        with tempfile.TemporaryDirectory() as tmp:
            store = str(Path(tmp) / "canon_store")
            driver = t81.make_persistent_driver(store)
            ref = driver.write_object(t81.ObjectType.RawBlock, data)
            self.assertEqual(driver.read_object_bytes(ref), data)
            del driver

            reopened = t81.make_persistent_driver(store)
            self.assertEqual(reopened.read_object_bytes(ref), data)
            del reopened


if __name__ == "__main__":
    unittest.main()
