"""L04 examples only; no local or remote Git writes."""
import unittest

import fixtures  # sets up the tools path for standalone discovery
from package import archive, inputs, verify as verify_archive
from release_check import check, date_key, SECTIONS, verify

BODY = "\n\n".join(f"### {name}\n\nTest" for name in SECTIONS)
LOG = ("## Ikke utgitt\n\n## v2028.02.29.1 – Justering\n\n" + BODY
       + "\n\n## v2028.02.29 – Første prøve\n\n" + BODY)


class Release(unittest.TestCase):
    def test_archive_identity(self):
        files = inputs()
        self.assertIn(b"GNU AFFERO GENERAL PUBLIC LICENSE", files["LICENSE"])
        self.assertIn(b"AGPL-3.0-only", files["NOTICE"])
        self.assertIn(b"MIT License", files["NOTICE"])
        self.assertIn(b"SIL OPEN FONT LICENSE", files["NOTICE"])
        self.assertFalse(any(name.startswith("docs/") for name in files))
        original = archive(files)
        verify_archive(original, files)
        for change in ({"runtime.json": b"{}"}, {"private.json": b"x"},
                       {"editor-card.js": files["editor-card.js"] + b" "}):
            with self.assertRaises(ValueError):
                verify_archive(archive(files | change), files)
        files.pop("translations/nb.json")
        with self.assertRaises(ValueError):
            verify_archive(original, files)

    def test_release_rules(self):
        check()
        self.assertGreater(date_key("v2028.02.29.10"), date_key("v2028.02.29.2"))
        self.assertGreater(date_key("v2028.03.01"), date_key("v2028.02.29.10"))
        for tag in ("v2026.02.29", "v2028.02.29.0", "v2028.02.29.01", "v2026.1.1",
                    "2026.12.15", "v2026.12.15a1", "v2026.12.15-rc1"):
            with self.assertRaises(ValueError):
                date_key(tag)
        self.assertEqual(verify(LOG, *["2028.02.29.1"]*3, tag="v2028.02.29.1", notes=BODY), BODY)

    def test_release_mismatch(self):
        v, tag = "2028.02.29.1", "v2028.02.29.1"
        for bad in ("", LOG.replace(tag, "v2028.02.29"), LOG.replace(tag, "v2028.02.28"),
                    LOG.replace("### Nytt", "### Annet"), LOG.replace(" – Justering", "")):
            with self.assertRaises(ValueError):
                verify(bad, v, v, v, tag=tag)
        for parts in [(v, v, "old"), (v, "old", v), ("old", v, v)]:
            with self.assertRaises(ValueError):
                verify(LOG, *parts)
        with self.assertRaises(ValueError):
            verify(LOG, v, v, v, tag=tag, notes="Annet")
        with self.assertRaises(ValueError):
            verify(LOG, v, v, v, tag="v2028.02.29")
        with self.assertRaises(ValueError):
            verify("## Ikke utgitt\n\nPrøve", *(["2026.12.15a2"]*3), tag="v2026.12.15")
