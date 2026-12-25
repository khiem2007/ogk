from agent.tray.app import _IPCPollWorker


def test_unexpected_poll_failure_signals_completion_and_next_poll_recovers():
    class IPC:
        count=0
        def receive(self):
            self.count+=1
            if self.count==1:
                raise RuntimeError('native collector failed')
            return {'payload':{'source':'measured'}}
    worker=_IPCPollWorker(IPC())
    errors=[]
    messages=[]
    worker.ipc_offline.connect(errors.append)
    worker.message_received.connect(messages.append)
    worker.poll_once()
    worker.poll_once()
    assert errors==['RuntimeError']
    assert messages==[{'payload':{'source':'measured'}}]
