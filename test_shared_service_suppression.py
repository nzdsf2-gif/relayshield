"""Major-domain shared-service suppression (2026-12-14), EXECUTED.

Live failure: google.com, github.com, microsoft.com, apple.com, bbc.com and
amazon.com all returned FLAGGED / IOC corpus=True / exit 1 on
2026-12-14, because the corpus holds rows keyed on the bare domains
(they are quoted inside criminal material). Suppression is
domain-level and corpus-only: the bare domain and www. host skip the
domain corpus query, while subdomains keep their own query, an exact
malicious URL still flags (label or no label), and Safe Browsing
still flags. example.com reserved behaviour is unchanged, and no
verdict may say "safe" or grade "low".

Run beside relayshield_api.py:
    python3 -m pytest test_shared_service_suppression.py -q
Upstreams (GSB / RDAP / DynamoDB) are stubbed; handlers are real.
"""
import json
import pathlib
import sys
import types
import unittest
import unittest.mock

ROOT = pathlib.Path(__file__).resolve().parent


class _Key:
    def __init__(self, name):
        self.name = name

    def eq(self, value):
        return ("key_eq", self.name, value)


class _Attr:
    def __init__(self, name):
        self.name = name

    def eq(self, value):
        return ("attr_eq", self.name, value)

    def is_in(self, values):
        return ("attr_in", self.name, tuple(values))


def _stub_aws():
    boto3 = types.ModuleType("boto3")
    boto3.__path__ = []
    boto3.resource = lambda *a, **k: unittest.mock.MagicMock()
    boto3.client = lambda *a, **k: unittest.mock.MagicMock()
    conditions = types.ModuleType("boto3.dynamodb.conditions")
    conditions.Key = _Key
    conditions.Attr = _Attr
    dynamodb_mod = types.ModuleType("boto3.dynamodb")
    dynamodb_mod.__path__ = []
    dynamodb_mod.conditions = conditions
    boto3.dynamodb = dynamodb_mod
    sess = types.ModuleType("boto3.session")
    sys.modules.setdefault("boto3", boto3)
    sys.modules.setdefault("boto3.dynamodb", dynamodb_mod)
    sys.modules.setdefault("boto3.dynamodb.conditions", conditions)
    sys.modules.setdefault("boto3.session", sess)
    bc = types.ModuleType("botocore")
    bc.__path__ = []
    ex = types.ModuleType("botocore.exceptions")

    class _CE(Exception):
        pass

    ex.ClientError = _CE
    ex.BotoCoreError = _CE
    bc.exceptions = ex
    sys.modules.setdefault("botocore", bc)
    sys.modules.setdefault("botocore.exceptions", ex)


_stub_aws()
sys.path.insert(0, str(ROOT))
import relayshield_api as api  # noqa: E402

MAJORS = ["google.com", "github.com", "microsoft.com", "apple.com",
          "amazon.com", "bbc.com"]
DOMAIN_ROWS = [{"ioc_value": d, "ioc_type": "domain", "malware": ""}
               for d in MAJORS]
EVIL_URL = "https://www.google.com/evil-kit-login"
EVIL_ROW = {"ioc_value": EVIL_URL, "ioc_type": "url", "malware": ""}


def _ddb(rows):
    """Fake corpus table keyed on ioc_value, honouring the type filter."""
    table = unittest.mock.MagicMock()

    def query(KeyConditionExpression=None, FilterExpression=None, Limit=5):
        _, _, value = KeyConditionExpression
        items = [r for r in rows if r["ioc_value"] == value]
        if FilterExpression and FilterExpression[0] == "attr_eq":
            items = [r for r in items if r["ioc_type"] == FilterExpression[2]]
        elif FilterExpression and FilterExpression[0] == "attr_in":
            items = [r for r in items if r["ioc_type"] in FilterExpression[2]]
        return {"Items": items[:Limit]}

    table.query.side_effect = query
    table.get_item.return_value = {}
    ddb = unittest.mock.MagicMock()
    ddb.Table.return_value = table
    return ddb, table


def _patches(rows, gsb_domains=(), gsb_urls=()):
    ddb, table = _ddb(rows)
    patches = [
        unittest.mock.patch.object(api, "_gsb_flagged_domains",
                                   lambda domains, key: set(gsb_domains)),
        unittest.mock.patch.object(api, "_gsb_flagged_exact",
                                   lambda urls, key: set(gsb_urls)),
        unittest.mock.patch.object(api, "_check_gsb",
                                   lambda domain, key: domain in gsb_domains),
        unittest.mock.patch.object(api, "_gsb_api_key", lambda: "k"),
        unittest.mock.patch.object(api, "_rdap_registration_age_days",
                                   lambda d: 9000),
        unittest.mock.patch.object(api, "dynamodb", ddb),
    ]
    return patches, table


class _Ctx:
    def __init__(self, patches):
        self.patches = patches

    def __enter__(self):
        for p in self.patches:
            p.start()
        return self

    def __exit__(self, *a):
        for p in self.patches:
            p.stop()


class Matcher(unittest.TestCase):
    def test_exact_www_case_port(self):
        for d in MAJORS:
            self.assertEqual(api._shared_service_domain(d), d)
            self.assertEqual(api._shared_service_domain("www." + d), d)
        self.assertEqual(api._shared_service_domain("WWW.GOOGLE.COM"),
                         "google.com")
        self.assertEqual(api._shared_service_domain("google.com:443"),
                         "google.com")
        self.assertEqual(api._shared_service_domain("google.com."),
                         "google.com")

    def test_subdomains_and_tricks_not_suppressed(self):
        for d in ["evil.google.com", "accounts.google.com",
                  "docs.github.com", "google.com.evil.com",
                  "notgoogle.com", "google.co.uk", "wikipedia.org", ""]:
            self.assertEqual(api._shared_service_domain(d), "", d)


class AssessDomain(unittest.TestCase):
    def test_majors_not_flagged_despite_domain_rows(self):
        patches, table = _patches(DOMAIN_ROWS)
        with _Ctx(patches):
            for d in MAJORS:
                out = api._assess_domain(d, False)
                self.assertFalse(out["flagged"], d)
                self.assertFalse(out["signals"]["ioc_corpus"], d)
                self.assertEqual(
                    out["signals"]["shared_service_suppressed"], d)
                self.assertEqual(api._link_check_level(out["signals"]),
                                 "unknown", d)
        table.query.assert_not_called()

    def test_subdomain_row_still_flags(self):
        rows = DOMAIN_ROWS + [{"ioc_value": "evil.google.com",
                               "ioc_type": "domain", "malware": "KitX"}]
        patches, _ = _patches(rows)
        with _Ctx(patches):
            out = api._assess_domain("evil.google.com", False)
        self.assertTrue(out["flagged"])
        self.assertTrue(out["signals"]["ioc_corpus"])
        self.assertEqual(out["signals"]["shared_service_suppressed"], "")

    def test_safe_browsing_still_flags_listed_domain(self):
        patches, _ = _patches(DOMAIN_ROWS)
        with _Ctx(patches):
            out = api._assess_domain("google.com", True)
        self.assertTrue(out["flagged"])
        self.assertTrue(out["signals"]["safe_browsing"])
        self.assertFalse(out["signals"]["ioc_corpus"])

    def test_unlisted_corpus_domain_still_flags(self):
        rows = [{"ioc_value": "bad-host-xyz.com",
                 "ioc_type": "domain", "malware": ""}]
        patches, _ = _patches(rows)
        with _Ctx(patches):
            out = api._assess_domain("bad-host-xyz.com", False)
        self.assertTrue(out["flagged"])
        self.assertTrue(out["signals"]["ioc_corpus"])

    def test_example_com_reserved_unchanged(self):
        patches, table = _patches(
            [{"ioc_value": "example.com", "ioc_type": "domain"}])
        with _Ctx(patches):
            out = api._assess_domain("example.com", False)
        table.query.assert_not_called()
        self.assertFalse(out["flagged"])
        self.assertTrue(any("IANA-reserved" in r for r in out["reasons"]))


class ExactUrl(unittest.TestCase):
    def test_ordinary_path_on_listed_domain_not_flagged(self):
        patches, _ = _patches(DOMAIN_ROWS + [EVIL_ROW])
        with _Ctx(patches):
            out = api._heuristic_url_check(
                "https://www.google.com/search?q=relayshield")
        self.assertFalse(out["flagged"])
        self.assertFalse(out["signals"]["ioc_corpus"])

    def test_exact_malicious_url_flags_without_label(self):
        patches, _ = _patches(DOMAIN_ROWS + [EVIL_ROW])
        with _Ctx(patches):
            out = api._heuristic_url_check(EVIL_URL)
        self.assertTrue(out["flagged"])
        self.assertTrue(out["signals"]["ioc_corpus"])
        self.assertTrue(any("this URL appears" in r
                            for r in out["reasons"]))

    def test_exact_url_scheme_variant_flags(self):
        row = {"ioc_value": "http://github.com/evil/repo",
               "ioc_type": "url", "malware": "KitY"}
        patches, _ = _patches(DOMAIN_ROWS + [row])
        with _Ctx(patches):
            out = api._heuristic_url_check("https://github.com/evil/repo")
        self.assertTrue(out["flagged"])
        self.assertEqual(out["malware_families"], ["KitY"])

    def test_batch_exact_flags_without_inheriting(self):
        patches, _ = _patches(DOMAIN_ROWS + [EVIL_ROW])
        patches.append(unittest.mock.patch.object(
            api, "_resolve_redirects_many",
            lambda urls: {u: (u, [{"url": u, "status": 200}], None)
                          for u in urls}))
        with _Ctx(patches):
            data = json.loads(api.handle_link_check(
                {"urls": ["https://www.google.com/", EVIL_URL]})["body"]
            )["data"]
        by_url = {r.get("url") or r.get("target"): r
                  for r in data["results"]}
        clean = by_url["https://www.google.com/"]
        evil = by_url[EVIL_URL]
        self.assertFalse(clean["flagged"])
        self.assertEqual(clean["level"], "unknown")
        self.assertTrue(evil["flagged"])
        self.assertEqual(evil["level"], "high")


if __name__ == "__main__":
    unittest.main()
