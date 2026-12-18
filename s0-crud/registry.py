from entity import (
    TestArtifactCRUD,
    TestContainerimageCRUD,
    TestDataitemCRUD,
    TestFunctionCRUD,
    TestModelCRUD,
    TestSecretCRUD,
    TestWorkflowCRUD,
)
from log_test import TestLogCRUD
from project import TestProjectCRUD
from run import TestRunCRUD
from task import TestTaskCRUD
from trigger import TestTriggerCRUD

TEST_CLASSES = [
    TestProjectCRUD,
    TestArtifactCRUD,
    TestDataitemCRUD,
    TestContainerimageCRUD,
    TestModelCRUD,
    TestSecretCRUD,
    TestFunctionCRUD,
    TestRunCRUD,
    TestTaskCRUD,
    TestWorkflowCRUD,
    TestTriggerCRUD,
    TestLogCRUD,
]
