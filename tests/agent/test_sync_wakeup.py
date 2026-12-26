from concurrent.futures import ThreadPoolExecutor
from agent.sync.worker import SyncBridge
from agent.sync.commands import ExecutionResult


def test_urgent_command_wakes_enforcement_and_waits_for_its_result():
    bridge=SyncBridge()
    with ThreadPoolExecutor(max_workers=1) as pool:
        result=pool.submit(bridge.execute,{'command_type':'CLEAR_MANUAL_LOCK'})
        assert bridge.enforcement_wake.wait(1)
        command,confirmation=bridge.commands.get(timeout=1)
        assert command['command_type']=='CLEAR_MANUAL_LOCK'
        assert not result.done()
        confirmation.set_result(ExecutionResult('executed','CONFIRMED'))
        assert result.result(timeout=1).result_code=='CONFIRMED'
