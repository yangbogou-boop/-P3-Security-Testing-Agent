"""Compatibility alias for the 13 IR-07 WP-04 pre-remediation acceptance criteria.

In IR-08A, all 13 criteria passed after production remediation and were migrated
into the formal test discovery path (`tests/test_ir08a_evidence_verification.py`)
to avoid duplicate maintenance while preserving direct invocation via:
    python -m unittest tests.ir07_pending_criteria -v
"""
import unittest

from tests.test_ir08a_evidence_verification import CorePendingAcceptanceCriteria

__all__ = ["CorePendingAcceptanceCriteria"]


if __name__ == "__main__":
    unittest.main()
