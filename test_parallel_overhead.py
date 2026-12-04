from src.parallel.parallel import TaskParallelSimulator
from src.parallel.task import ParallelTask


def test_optional_parallel_overhead():
    tasks = [ParallelTask("T1", "J1", 0, 4)]

    baseline = TaskParallelSimulator(
        tasks, core_count=1
    ).run()

    result = TaskParallelSimulator(
        tasks, core_count=1, overhead_enabled=True
    ).run()

    assert baseline["makespan"] == 4
    assert result["makespan"] == 6
    assert result["total_overhead"] == 2
    assert result["memory_contention_time"] == 0
    assert len(result["overhead_events"]) == 1


def test_parallel_overhead_accounting():
    tasks = [
        ParallelTask("T1", "J1", 0, 4),
        ParallelTask("T2", "J1", 0, 4)
    ]

    result = TaskParallelSimulator(
        tasks, core_count=2, overhead_enabled=True
    ).run()

    assert result["makespan"] == 6
    assert result["total_overhead"] == 4
    assert result["core_utilization"] == [100, 100]
