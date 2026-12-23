import tempfile
import unittest
from pathlib import Path

from src.api_doc_sync.drift import (
    compare_models,
    detect_drift,
    load_baseline,
)
from src.api_doc_sync.markdown import render_markdown

from src.api_doc_sync.model import (
    CanonicalApiModel,
    OperationFact,
    PathFact,
    SchemaFact,
    TagFact,
)

from src.api_doc_sync.errors import ParseError


class DriftTests(unittest.TestCase):
    def test_unchanged_markdown_has_no_drift(self):
        model = CanonicalApiModel(
            openapi_version="3.1.0",
            operations=(
                OperationFact(path="/pets", method="GET", summary="List pets"),
            ),
        )
        markdown = render_markdown(model)

        result = detect_drift(markdown, model)

        self.assertFalse(result.has_drift)
        self.assertEqual(result.changed_facts, ())

    def test_operation_change_is_drift(self):
        baseline = CanonicalApiModel(
            openapi_version="3.1.0",
            operations=(OperationFact(path="/pets", method="GET"),),
        )
        candidate = CanonicalApiModel(
            openapi_version="3.1.0",
            operations=(OperationFact(path="/pets", method="POST"),),
        )

        result = compare_models(baseline, candidate)

        self.assertTrue(result.has_drift)
        self.assertIn("operations", result.changed_facts)

    def test_tag_changes_are_semantic_drift(self):
        baseline = CanonicalApiModel(
            openapi_version="3.1.0",
            tags=(TagFact(name="Pets"),),
        )
        candidate = CanonicalApiModel(
            openapi_version="3.1.0",
            tags=(TagFact(name="Animals"),),
        )

        result = compare_models(baseline, candidate)

        self.assertTrue(result.has_drift)
        self.assertIn("tags", result.changed_facts)

    def test_missing_baseline_is_explicit_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "docs" / "api.md"
            with self.assertRaises(ParseError):
                load_baseline(str(path))

    def test_invalid_baseline_metadata_is_explicit_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api.md"
            path.write_text("# API\n", encoding="utf-8")
            with self.assertRaises(ParseError):
                load_baseline(str(path))

    def test_empty_optional_collections_are_not_missing_facts(self):
        model = CanonicalApiModel(openapi_version="3.1.0")

        result = compare_models(model, model)

        self.assertEqual(result.missing_facts, ())

    def test_expected_invalid_and_unresolved_facts_are_counted(self):
        baseline = CanonicalApiModel(openapi_version="3.1.0")
        candidate = CanonicalApiModel(
            openapi_version="3.1.0",
            missing_facts=(
                "GET /pets: responses",
                "response 200: description",
                "schema Pet: unresolved schema",
            ),
        )

        result = compare_models(baseline, candidate)

        self.assertEqual(result.missing_facts, candidate.missing_facts)

    def test_added_operation_is_reported_in_detail(self):
        baseline = CanonicalApiModel(
            openapi_version="3.1.0",
            paths=(PathFact(path="/health"),),
            operations=(
                OperationFact(path="/health", method="GET"),
            ),
        )
        candidate = CanonicalApiModel(
            openapi_version="3.1.0",
            paths=(
                PathFact(path="/health"),
                PathFact(path="/patients"),
            ),
            operations=(
                OperationFact(path="/health", method="GET"),
                OperationFact(path="/patients", method="GET"),
            ),
        )

        result = compare_models(baseline, candidate)

        self.assertTrue(result.has_drift)
        self.assertEqual(result.changes["added_paths"], ["/patients"])
        self.assertEqual(
            result.changes["added_operations"],
            ["GET /patients"],
        )

    def test_added_schema_and_fields_are_reported(self):
        baseline = CanonicalApiModel(openapi_version="3.1.0")
        candidate = CanonicalApiModel(
            openapi_version="3.1.0",
            schemas=(
                SchemaFact(
                    name="Patient",
                    media_type="schema",
                    schema={
                        "type": "object",
                        "properties": {
                            "patient_id": {"type": "integer"},
                            "email": {"type": "string"},
                        },
                    },
                ),
            ),
        )

        result = compare_models(baseline, candidate)

        self.assertIn("Patient", result.changes["added_schemas"])
        self.assertEqual(
            result.changes["added_schema_fields"]["Patient"],
            ["email", "patient_id"],
        )

    def test_removed_schema_field_is_reported(self):
        baseline = CanonicalApiModel(
            openapi_version="3.1.0",
            schemas=(
                SchemaFact(
                    name="Patient",
                    media_type="schema",
                    schema={
                        "type": "object",
                        "properties": {
                            "patient_id": {"type": "integer"},
                            "phone": {"type": "string"},
                        },
                    },
                ),
            ),
        )
        candidate = CanonicalApiModel(
            openapi_version="3.1.0",
            schemas=(
                SchemaFact(
                    name="Patient",
                    media_type="schema",
                    schema={
                        "type": "object",
                        "properties": {
                            "patient_id": {"type": "integer"},
                        },
                    },
                ),
            ),
        )

        result = compare_models(baseline, candidate)

        self.assertEqual(
            result.changes["removed_schema_fields"]["Patient"],
            ["phone"],
        )

    def test_removed_path_operation_and_schema_are_reported(self):
        baseline = CanonicalApiModel(
            openapi_version="3.1.0",
            paths=(PathFact(path="/patients"),),
            operations=(OperationFact(path="/patients", method="GET"),),
            schemas=(
                SchemaFact(
                    name="Patient",
                    media_type="schema",
                    schema={"type": "object", "properties": {"email": {"type": "string"}}},
                ),
            ),
        )
        candidate = CanonicalApiModel(openapi_version="3.1.0")

        result = compare_models(baseline, candidate)

        self.assertEqual(result.changes["removed_paths"], ["/patients"])
        self.assertEqual(result.changes["removed_operations"], ["GET /patients"])
        self.assertEqual(result.changes["removed_schemas"], ["Patient"])
        self.assertEqual(result.changes["removed_schema_fields"]["Patient"], ["email"])

    def test_modified_path_and_operation_are_reported(self):
        baseline = CanonicalApiModel(
            openapi_version="3.1.0",
            paths=(PathFact(path="/patients", summary="Old"),),
            operations=(OperationFact(path="/patients", method="GET", summary="Old"),),
        )
        candidate = CanonicalApiModel(
            openapi_version="3.1.0",
            paths=(PathFact(path="/patients", summary="New"),),
            operations=(OperationFact(path="/patients", method="GET", summary="New"),),
        )

        result = compare_models(baseline, candidate)

        self.assertEqual(result.changes["modified_paths"], ["/patients"])
        self.assertEqual(result.changes["modified_operations"], ["GET /patients"])
        self.assertEqual(result.changes["added_paths"], [])
        self.assertEqual(result.changes["removed_operations"], [])

    def test_modified_schema_and_field_are_reported(self):
        def model(field_type):
            return CanonicalApiModel(
                openapi_version="3.1.0",
                schemas=(
                    SchemaFact(
                        name="Patient",
                        media_type="schema",
                        schema={
                            "type": "object",
                            "properties": {"patient_id": {"type": field_type}},
                        },
                    ),
                ),
            )

        result = compare_models(model("integer"), model("string"))

        self.assertEqual(result.changes["modified_schemas"], ["Patient"])
        self.assertEqual(
            result.changes["modified_schema_fields"]["Patient"],
            ["patient_id"],
        )
        self.assertEqual(result.changes["added_schema_fields"], {})
        self.assertEqual(result.changes["removed_schema_fields"], {})

    def test_identical_models_report_no_changes_in_any_category(self):
        model = CanonicalApiModel(
            openapi_version="3.1.0",
            paths=(PathFact(path="/health"),),
            operations=(OperationFact(path="/health", method="GET"),),
        )

        result = compare_models(model, model)

        self.assertFalse(result.has_drift)
        self.assertEqual(len(result.changes), 12)
        self.assertTrue(all(not value for value in result.changes.values()))

    def test_optional_not_found_values_are_not_missing_facts(self):
        model = CanonicalApiModel(
            openapi_version="3.1.0",
            paths=(
                PathFact(path="/health", summary="Not Found"),
            ),
            operations=(
                OperationFact(
                    path="/health",
                    method="GET",
                    summary="Not Found",
                ),
            ),
            schemas=(
                SchemaFact(
                    name="Health",
                    media_type="schema",
                    schema={"type": "object"},
                ),
            ),
        )

        result = compare_models(model, model)

        self.assertEqual(result.missing_facts, ())


if __name__ == "__main__":
    unittest.main()
