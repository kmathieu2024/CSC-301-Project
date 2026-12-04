# Manager request adapters for multicore execution.

def process_file_and_blocking_requests(self, process):
    executed = process.burst_time - process.remaining_time
    key = (process.pid, executed)
    if (
        executed in process.file_requests
        and key not in self._files_done
    ):
        command = process.file_requests[executed]
        if self.security_manager is not None:
            self.security_manager.set_context(
                self.current_time, self.scenario_id
            )
        try:
            self.file_manager.set_simulation_time(
                self._file_time_offset + self.current_time
            )
            result = self.file_manager.execute_command(
                command,
                process_id=process.pid,
                user=process.pid,
            )
        except Exception as error:
            # Authorization is recorded before the file operation
            # mutates state. Preserve both records if a later,
            # unexpected exception aborts the simulation step.
            self._sync_security_events()
            self._append_file_request_event(
                process, command, error=error
            )
            raise
        else:
            self._sync_security_events()
            self._append_file_request_event(
                process, command, result=result
            )
            self._files_done.add(key)
    if executed in process.blocking_requests and key not in self._blocks_done:
        duration = process.blocking_requests[executed]
        self._blocks_done.add(key)
        self._block_process(process, duration)
        return True

    return False

def process_device_and_network_requests(self, process):
    executed = process.burst_time - process.remaining_time
    key = (process.pid, executed)
    if (executed in process.device_requests
            and key not in self._device_submitted):
        if self._submit_device_request(process, key):
            return True
    if (executed in process.network_requests
            and key not in self._network_submitted):
        if self._submit_network_request(process, key):
            return True

    return False
