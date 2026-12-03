from src.parallel.parallel import TaskParallelSimulator
from src.parallel.task import ParallelTask
from src.parallel.sync import deadlock_demo


def test_deterministic_parallel_replay():
    def execute():
        return TaskParallelSimulator(
            [ParallelTask("T1", "J1", 0, 4), ParallelTask("T2", "J1", 0, 3)],
            core_count=2,
            overhead_enabled=True,
        ).run()

    assert execute() == execute()


def test_parallel_task_completion():
    result = TaskParallelSimulator([ParallelTask("T1", "J1", 0, 4)], core_count=1).run()

    assert result["task_states"][0]["state"] == "TERMINATED"
    assert result["task_states"][0]["completion_time"] == 4


def test_deadlock_detection_and_recovery():
    result = deadlock_demo()

    assert result["deadlock_detected"]
    assert result["resolved"]
    assert set(result["resources"]) == {"R1", "R2"}
