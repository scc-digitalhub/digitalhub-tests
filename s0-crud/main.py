"""
Main test runner for CRUD tests.
"""

import os
import sys
from pathlib import Path

import digitalhub as dh
from digitalhub.utils.exceptions import EntityNotExistsError

sys.path.append(str(Path(__file__).resolve().parents[1]))
from registry import TEST_CLASSES

from checks import wait_deleted
from logging_utils import configure_logging

PROJECT_NAME_TEST = os.environ.get("PROJECT_NAME_TEST", "digitalhub-tests")
logger = configure_logging(__name__)


def run_test_class(test_class, project):
    """Run all test methods in a test class, each after the cleanup of the class."""
    logger.info("Running %s", test_class.__name__)

    instance = test_class(project)
    test_methods = [m for m in dir(instance) if m.startswith("test_")]

    passed = 0
    failed = 0

    for method_name in test_methods:
        try:
            logger.info("  ▶ %s...", method_name)
            instance.cleanup()
            getattr(instance, method_name)()
            passed += 1
        except Exception:
            logger.exception("✗ FAILED")
            failed += 1

    logger.info("  Results: %s passed, %s failed", passed, failed)
    return passed, failed


def main():
    """Run all CRUD tests."""
    logger.info("DIGITALHUB SDK - CRUD TESTS")

    try:
        old = dh.get_project(PROJECT_NAME_TEST)
    except EntityNotExistsError:
        pass
    else:
        dh.delete_project(old.name)
        wait_deleted(old, timeout=600)
    p = dh.new_project(PROJECT_NAME_TEST)
    p.share("*")

    total_passed = 0
    total_failed = 0

    for test_class in TEST_CLASSES:
        passed, failed = run_test_class(test_class, p)
        total_passed += passed
        total_failed += failed

    # Final summary
    logger.info("FINAL SUMMARY")
    logger.info("Total tests: %s", total_passed + total_failed)
    logger.info("Passed: %s", total_passed)
    logger.info("Failed: %s", total_failed)

    if total_failed > 0:
        sys.exit(1)
    else:
        logger.info("✓ All tests passed!")
        sys.exit(0)


if __name__ == "__main__":
    main()
