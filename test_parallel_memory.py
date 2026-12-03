from src.parallel.parallel import TaskParallelSimulator
from src.parallel.task import ParallelTask


def test_parallel_memory_manager():
    tasks = [
        ParallelTask("T1", "J1", 0, 4, memory_address=0),
        ParallelTask("T2", "J1", 0, 4, memory_address=8),
    ]

    result = TaskParallelSimulator(
        tasks, core_count=2, overhead_enabled=True
    ).run()

    assert result["memory_metrics"]["references"] == 2
    assert result["memory_metrics"]["faults"] == 2
    assert result["memory_contention_time"] >= 1
    assert len(result["memory_events"]) == 2
