"""Pure JSON inventory tests: no HTTP service, model, or execution path."""
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from security_core import contract_inventory as inventory


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def small_document():
    return {
        "openapi": "3.0.3", "info": {"title": "Example", "version": "1.0.0"},
        "servers": [{"url": "http://127.0.0.1:12345"}],
        "paths": {"/sample": {"get": {
            "operationId": "read_sample", "parameters": [],
            "responses": {"200": {"description": "Example"}},
        }}},
    }


class ContractInventoryTest(unittest.TestCase):
    def test_small_document_identity_and_limits_separate(self):
        raw = encode(small_document())
        result = inventory.inspect_document(raw)
        self.assertEqual(result, inventory.inspect_document(raw))
        self.assertEqual(result["source"]["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(result["source"]["byte_length"], len(raw))
        self.assertEqual(result["source"]["declared_product_version"], "1.0.0")
        self.assertEqual(result["mode"], "DESK_REVIEW_ONLY")
        self.assertEqual(result["execution"], "NO_EXECUTION")
        self.assertEqual(result["full_openapi_validation"], "NOT_PERFORMED")
        self.assertEqual(result["narrow_profile_comparison"]["classification"],
                         "NO_OBSERVED_PROFILE_GAPS")
        self.assertEqual(result["execution_compatibility"], "NOT_EVALUATED")
        self.assertEqual(result["authorization"], "NOT_ASSESSED")
        self.assertEqual(result["source"]["provenance"], "NOT_VERIFIED")
        self.assertEqual(result["security_detection"], "NOT_MEASURED")
        self.assertEqual(result["narrow_profile_comparison"]["max_source_bytes"], 65536)
        self.assertEqual(result["narrow_profile_comparison"]["max_paths"], 64)
        self.assertEqual(result["inventory"]["paths"]["declared"], 1)
        self.assertEqual(result["inventory"]["operations"]["by_method"]["get"], 1)

    def test_original_bytes_not_normalized(self):
        raw = encode(small_document())
        with_newline = raw + b"\r\n"
        a = inventory.inspect_document(raw)
        b = inventory.inspect_document(with_newline)
        self.assertEqual(a["inventory"], b["inventory"])
        self.assertNotEqual(a["source"]["sha256"], b["source"]["sha256"])
        self.assertEqual(b["source"]["byte_length"], len(raw) + 2)

    def test_aggregate_categories_and_reference_non_resolution(self):
        document = small_document()
        document["info"]["description"] = "OMITTED_PRIVATE_NOTE"
        document["servers"] = [{"url": "https://example.invalid/OMITTED_ADDRESS"}]
        document["components"] = {
            "schemas": {"Sample": {"type": "object"}},
            "securitySchemes": {
                "OMITTED_NAME": {"type": "apiKey", "name": "OMITTED_HEADER", "in": "header"},
                "ref_scheme": {"$ref": "OMITTED_EXTERNAL.json"},
            },
        }
        path = document["paths"]["/sample"]
        path["parameters"] = [{"$ref": "#/components/parameters/Sample"}]
        path["get"]["parameters"] = [
            {"name": "q", "in": "query", "required": False, "schema": {"type": "integer"}},
            {"name": "id", "in": "header", "content": {}},
        ]
        path["get"]["responses"] = {
            "200": {"description": "OK", "content": {"application/json": {
                "schema": {"$ref": "#/components/schemas/Sample"}}}},
            "404": {"description": "Missing"}, "default": {"$ref": "OMITTED_RESPONSE.json"},
        }
        path["post"] = {
            "requestBody": {"description": "OMITTED_BODY"},
            "responses": {"2XX": {"description": "Result"}}, "security": [],
            "servers": [{"url": "OMITTED_OVERRIDE"}],
        }
        path["x-note"] = "OMITTED_EXTENSION"
        document["paths"]["x-note"] = "OMITTED_PATH_EXTENSION"
        document["paths"]["/ref"] = {"$ref": "OMITTED_PATH.json"}

        result = inventory.inspect_document(encode(document))
        inv = result["inventory"]
        self.assertEqual(inv["paths"]["declared"], 2)
        self.assertEqual(inv["paths"]["extension_entries"], 1)
        self.assertEqual(inv["paths"]["without_declared_operations"], 1)
        self.assertEqual(inv["operations"]["total"], 2)
        self.assertEqual(inv["operations"]["by_method"]["post"], 1)
        self.assertEqual(inv["operations"]["with_status_outside_narrow_profile"], 2)
        self.assertEqual(inv["operations"]["with_detailed_responses"], 1)
        self.assertEqual(inv["parameters"]["total"], 3)
        self.assertEqual(inv["parameters"]["reference_declarations"], 1)
        self.assertEqual(inv["parameters"]["by_location"]["query"], 1)
        self.assertEqual(inv["parameters"]["by_location"]["header"], 1)
        self.assertEqual(inv["responses"]["by_status"]["other_numeric"], 1)
        self.assertEqual(inv["responses"]["by_status"]["default"], 1)
        self.assertEqual(inv["responses"]["by_status"]["range"], 1)
        self.assertEqual(inv["syntactic_ref_occurrences"],
                         {"same_document_fragment": 2, "other_reference": 3, "nonstring": 0})
        self.assertEqual(inv["component_schema_count"], 1)
        self.assertEqual(inv["security_scheme_types"]["apiKey"], 1)
        self.assertEqual(inv["security_scheme_types"]["reference"], 1)
        self.assertEqual(inv["root_servers"]["other_form"], 1)
        self.assertEqual(result["reference_resolution"], "NOT_PERFORMED")
        self.assertEqual(result["narrow_profile_comparison"]["classification"], "KNOWN_STATIC_GAPS")
        gaps = result["narrow_profile_comparison"]["observed_gap_codes"]
        for gap in ("NON_GET_OPERATIONS", "SERVER_DECLARATION_OUTSIDE_CURRENT_PROFILE",
                    "REFERENCES_PRESENT_NOT_RESOLVED", "RESPONSE_DECLARATIONS_OUTSIDE_CURRENT_PROFILE",
                    "PARAMETER_DECLARATIONS_OUTSIDE_CURRENT_PROFILE", "REQUEST_BODY_DECLARATIONS_PRESENT",
                    "SECURITY_DECLARATIONS_PRESENT", "SERVER_OVERRIDES_PRESENT"):
            self.assertIn(gap, gaps)
        serialized = json.dumps(result)
        self.assertNotIn("OMITTED_", serialized)
        self.assertNotIn("/sample", serialized)
        self.assertNotIn("http://", serialized)
        self.assertNotIn("https://", serialized)

    def test_medium_document_over_old_gate_is_inventory_not_execution(self):
        document = small_document()
        example = {"description": "ordinary metadata " * 160,
                   "responses": {"200": {"description": "Example"}}}
        document["paths"] = {
            f"/record-{index}": ({"get": example, "post": example} if index < 220 else {"get": example})
            for index in range(400)
        }
        raw = encode(document)
        self.assertGreater(len(raw), 1_000_000)
        result = inventory.inspect_document(raw)
        self.assertEqual(result["inventory"]["paths"]["declared"], 400)
        self.assertEqual(result["inventory"]["operations"]["total"], 620)
        self.assertEqual(result["inventory"]["operations"]["by_method"]["get"], 400)
        self.assertEqual(result["inventory"]["operations"]["by_method"]["post"], 220)
        self.assertIn("SOURCE_BYTES_OVER_CURRENT_PROFILE_LIMIT",
                      result["narrow_profile_comparison"]["observed_gap_codes"])
        self.assertIn("PATH_COUNT_OUTSIDE_CURRENT_PROFILE",
                      result["narrow_profile_comparison"]["observed_gap_codes"])
        self.assertEqual(result["execution"], "NO_EXECUTION")
        self.assertEqual(result["execution_compatibility"], "NOT_EVALUATED")

    def test_strict_duplicate_keys(self):
        for raw in (b'{"openapi":"3.0.3","openapi":"3.1.0"}',
                    b'{"paths":{"/x":{},"/x":{}}}',
                    b'{"a":1,"\\u0061":2}'):
            with self.subTest(raw=raw), self.assertRaisesRegex(inventory.InventoryError, "DUPLICATE_JSON_KEY"):
                inventory.inspect_document(raw)

    def test_nonfinite_numbers_and_overlong_number(self):
        for raw in (b'{"x":NaN}', b'{"x":Infinity}', b'{"x":-Infinity}', b'{"x":1e400}'):
            with self.subTest(raw=raw), self.assertRaisesRegex(inventory.InventoryError, "NONFINITE_JSON_NUMBER"):
                inventory.inspect_document(raw)
        with self.assertRaisesRegex(inventory.InventoryError, "NUMBER_LENGTH_LIMIT"):
            inventory.inspect_document(b'{"x":' + b"1" * (inventory.MAX_NUMBER_CHARS + 1) + b"}")

    def test_invalid_document_bytes_and_unicode(self):
        for raw, code in ((b'', "DOCUMENT_SIZE_LIMIT"), (b'\xff', "INVALID_UTF8"),
                          (b'[]', "INVALID_DOCUMENT_STRUCTURE"), (b'{}{}', "INVALID_JSON"),
                          (b'\xef\xbb\xbf{}', "INVALID_JSON"),
                          (b'{"x":"\\ud800"}', "INVALID_UNICODE_SCALAR"),
                          (b'{"\\ud800":1}', "INVALID_UNICODE_SCALAR")):
            with self.subTest(code=code), self.assertRaisesRegex(inventory.InventoryError, code):
                inventory.inspect_document(raw)

    def test_resource_bounds_and_depth_ignores_string_literals(self):
        with self.assertRaisesRegex(inventory.InventoryError, "DOCUMENT_SIZE_LIMIT"):
            inventory.inspect_document(b" " * (inventory.MAX_INPUT_BYTES + 1))
        nested = b"[" * (inventory.MAX_DEPTH + 1) + b"0" + b"]" * (inventory.MAX_DEPTH + 1)
        with self.assertRaisesRegex(inventory.InventoryError, "JSON_DEPTH_LIMIT"):
            inventory.inspect_document(nested)
        doc = small_document()
        doc["info"]["description"] = "[{" * (inventory.MAX_DEPTH + 1) + '"\\'
        self.assertEqual(inventory.inspect_document(encode(doc))["mode"], inventory.MODE)
        with patch.object(inventory, "MAX_NODES", 8):
            with self.assertRaisesRegex(inventory.InventoryError, "JSON_NODE_LIMIT"):
                inventory.inspect_document(encode(doc))
        with patch.object(inventory, "MAX_CONTAINER_ITEMS", 2):
            with self.assertRaisesRegex(inventory.InventoryError, "JSON_CONTAINER_LIMIT"):
                inventory.inspect_document(encode(doc))

    def test_unsupported_format_and_bad_shapes(self):
        for change in ({"openapi": "2.0"}, {"openapi": "3.2.0"},
                       {"openapi": {"unexpected": True}}):
            doc = {**small_document(), **change}
            with self.assertRaisesRegex(inventory.InventoryError, "UNSUPPORTED_OPENAPI_VERSION"):
                inventory.inspect_document(encode(doc))
        for bad in ({"paths": []}, {"paths": {"/x": {"get": []}}},
                    {"paths": {"bad_path": {}}}, {"paths": {"/x": {"get": {"responses": []}}}}):
            with self.subTest(bad=bad), self.assertRaises(inventory.InventoryError):
                inventory.inspect_document(encode({**small_document(), **bad}))

    def test_untrusted_freeform_version_not_echoed(self):
        doc = small_document()
        doc["info"]["version"] = "OMITTED_FREE_FORM_VERSION"
        result = inventory.inspect_document(encode(doc))
        self.assertIsNone(result["source"]["declared_product_version"])
        self.assertTrue(result["source"]["product_version_omitted"])
        self.assertNotIn("OMITTED_FREE_FORM_VERSION", json.dumps(result))

    def test_only_bounded_numeric_dotted_product_version_is_echoed(self):
        for version in ("29.0.0", "1.2", "2026.12.30.1"):
            doc = small_document()
            doc["info"]["version"] = version
            raw = encode(doc)
            result = inventory.inspect_document(raw)
            self.assertEqual(result["source"]["declared_product_version"], version)
            self.assertFalse(result["source"]["product_version_omitted"])
            self.assertEqual(result["source"]["sha256"], hashlib.sha256(raw).hexdigest())
        for version in ("1.0.0-EXAMPLEPRIVATEVALUE", "29.0.0+OMITTED_BUILD",
                        "v29.0.0", "1", "12345.1", "1.2.3.4.5"):
            with self.subTest(version=version):
                doc = small_document()
                doc["info"]["version"] = version
                raw = encode(doc)
                result = inventory.inspect_document(raw)
                self.assertIsNone(result["source"]["declared_product_version"])
                self.assertTrue(result["source"]["product_version_omitted"])
                self.assertEqual(result["source"]["sha256"], hashlib.sha256(raw).hexdigest())
                self.assertNotIn("EXAMPLEPRIVATEVALUE", json.dumps(result))
                self.assertNotIn("OMITTED_BUILD", json.dumps(result))

    def test_local_file_and_cli_no_write(self):
        raw = encode(small_document()) + b"\r\n"
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "ordinary.json"
            source.write_bytes(raw)
            self.assertEqual(inventory.read_local_document(source), raw)
            original_files = tuple(sorted(Path(folder).iterdir()))
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(inventory.main([str(source)]), 0)
            self.assertEqual(json.loads(output.getvalue())["source"]["sha256"],
                             hashlib.sha256(raw).hexdigest())
            self.assertEqual(source.read_bytes(), raw)
            self.assertEqual(tuple(sorted(Path(folder).iterdir())), original_files)
            with self.assertRaisesRegex(inventory.InventoryError, "REGULAR_FILE_REQUIRED"):
                inventory.read_local_document(folder)

    def test_reject_url_unc_and_missing_without_echo(self):
        for source in ("https://example.invalid/OMITTED_PATH", r"\\server\share\document.json",
                       "../OMITTED_PATH"):
            with self.subTest(source=source):
                output = io.StringIO()
                with redirect_stdout(output):
                    self.assertEqual(inventory.main([source]), 2)
                result = json.loads(output.getvalue())
                self.assertEqual(result["error"], "LOCAL_FILE_REQUIRED")
                self.assertEqual(result["execution"], "NO_EXECUTION")
                self.assertNotIn("OMITTED_PATH", output.getvalue())

    def test_invalid_cli_arguments_use_fixed_diagnostic(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(inventory.main(["ordinary.json", "OMITTED_EXTRA"]), 2)
        self.assertEqual(json.loads(output.getvalue())["error"], "INVALID_CLI_ARGUMENTS")
        self.assertNotIn("OMITTED_EXTRA", output.getvalue())

    def test_reference_nonstring_count_and_openapi_31_components_only(self):
        doc = {"openapi": "3.1.0", "info": {"version": "1.0"},
               "components": {"schemas": {"Any": {"$ref": 42}}}}
        result = inventory.inspect_document(encode(doc))
        self.assertEqual(result["inventory"]["syntactic_ref_occurrences"]["nonstring"], 1)
        self.assertEqual(result["inventory"]["paths"]["declared"], 0)
        self.assertIn("NO_DECLARED_OPERATIONS", result["narrow_profile_comparison"]["observed_gap_codes"])
        self.assertEqual(result["full_openapi_validation"], "NOT_PERFORMED")


if __name__ == "__main__":
    unittest.main()
