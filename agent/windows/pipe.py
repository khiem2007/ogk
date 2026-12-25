"""Message-mode local Named Pipe with deadlines and OS token authentication."""
from __future__ import annotations
import ctypes
from ctypes import wintypes
import json
import threading
import time
from agent.windows.diagnostics import timed

PIPE_NAME = r"\\.\pipe\OpenGuardKidsB05"


def identity(pid):
    import win32api, win32security, win32ts
    process = win32api.OpenProcess(0x1000, False, pid)
    try:
        token = win32security.OpenProcessToken(process, 8)
        try:
            sid = win32security.ConvertSidToStringSid(win32security.GetTokenInformation(token, win32security.TokenUser)[0])
            return sid, win32ts.ProcessIdToSessionId(pid), pid
        finally:
            token.Close()
    finally:
        process.Close()


def pipe_pid(handle, server=False):
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    function = kernel.GetNamedPipeServerProcessId if server else kernel.GetNamedPipeClientProcessId
    function.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.ULONG)]
    pid = wintypes.ULONG()
    if not function(int(handle), ctypes.byref(pid)):
        raise ctypes.WinError(ctypes.get_last_error())
    return pid.value


def authenticate_server(pid):
    import win32service
    manager=win32service.OpenSCManager(None,None,win32service.SC_MANAGER_CONNECT)
    try:
        service=win32service.OpenService(manager,'OpenGuardKidsB05',
            win32service.SERVICE_QUERY_STATUS|win32service.SERVICE_QUERY_CONFIG)
        try:
            state=win32service.QueryServiceStatusEx(service)
            account=win32service.QueryServiceConfig(service)[7]
            if state['ProcessId']!=pid or account.casefold() not in ('localsystem','nt authority\\system'):
                raise PermissionError('Pipe server is not the registered LocalSystem service')
        finally:
            win32service.CloseServiceHandle(service)
    finally:
        win32service.CloseServiceHandle(manager)


def exchange(raw: bytes, endpoint=PIPE_NAME, timeout=1.5):
    import win32file, win32pipe, pywintypes, win32event
    if len(raw)>4096:
        raise ValueError('IPC payload too large')
    win32pipe.WaitNamedPipe(endpoint, int(timeout*1000))
    handle = win32file.CreateFile(endpoint, 0xC0000000, 0, None, 3, 0x40000000, None)
    try:
        authenticate_server(pipe_pid(handle, server=True))
        win32pipe.SetNamedPipeHandleState(handle, 2, None, None)
        deadline = time.monotonic()+timeout
        def complete(operation):
            remaining = max(0,int((deadline-time.monotonic())*1000))
            if win32event.WaitForSingleObject(operation.hEvent, remaining) != 0:
                win32file.CancelIoEx(handle, operation)
                # Do not release the OVERLAPPED or buffer before cancellation completes.
                win32event.WaitForSingleObject(operation.hEvent, -1)
                raise TimeoutError('IPC deadline expired')
            return win32file.GetOverlappedResult(handle, operation, False)
        write = pywintypes.OVERLAPPED()
        write.hEvent = win32event.CreateEvent(None, True, False, None)
        try:
            win32file.WriteFile(handle, raw, write)
            complete(write)
        finally:
            write.hEvent.Close()
        read = pywintypes.OVERLAPPED()
        read.hEvent = win32event.CreateEvent(None, True, False, None)
        buffer = win32file.AllocateReadBuffer(4096)
        try:
            win32file.ReadFile(handle, buffer, read)
            length = complete(read)
            response = json.loads(bytes(buffer[:length]))
        finally:
            read.hEvent.Close()
        ack = pywintypes.OVERLAPPED()
        ack.hEvent = win32event.CreateEvent(None, True, False, None)
        try:
            win32file.WriteFile(handle, b'\x06', ack)
            complete(ack)
        finally:
            ack.hEvent.Close()
        return response
    finally:
        handle.Close()


class PipeServer:
    def __init__(self, broker):
        self.broker = broker
        self.stop = threading.Event()
        self.ready = threading.Event()
        self.error = None
        self.thread = threading.Thread(target=self.run, name='ogk-pipe', daemon=True)

    def run(self):
        import win32pipe, win32file, win32security, pywintypes
        try:
            # Resolve a SID directly; never derive access from an untrusted client name.
            descriptor = win32security.ConvertStringSecurityDescriptorToSecurityDescriptor(
                f'D:P(A;;GA;;;SY)(A;;GRGW;;;{self.broker.child_sid})',1)
            attributes = pywintypes.SECURITY_ATTRIBUTES()
            attributes.SECURITY_DESCRIPTOR = descriptor
            handle = win32pipe.CreateNamedPipe(PIPE_NAME, 3 | 0x00080000,
                4 | 2 | 1 | 8, 1, 4096, 4096, 1000, attributes)
            self.ready.set()
            try:
                while not self.stop.is_set():
                    while not self.stop.wait(.01):
                        try:
                            win32pipe.ConnectNamedPipe(handle,None)
                            break
                        except pywintypes.error as exc:
                            if exc.winerror==535:
                                break
                            if exc.winerror==232:
                                # A client may close before ConnectNamedPipe sees
                                # it. Reset that connection before listening again.
                                try:
                                    win32pipe.DisconnectNamedPipe(handle)
                                except pywintypes.error:
                                    pass
                                continue
                            if exc.winerror!=536:
                                raise
                    deadline = time.monotonic()+1.5
                    while not self.stop.is_set() and time.monotonic()<deadline:
                        try:
                            _, raw = win32file.ReadFile(handle,4097)
                            if raw:
                                try:
                                    with timed('service.ipc'):
                                        response = self.broker.exchange(bytes(raw), identity(pipe_pid(handle)))
                                except PermissionError:
                                    response = b'{"error":"PermissionError"}'
                                except (ValueError,TypeError,KeyError,AttributeError,OverflowError,RecursionError,OSError,pywintypes.error):
                                    response = b'{"error":"IPC_REJECTED"}'
                                win32file.WriteFile(handle,response)
                                # Wait for the client's receipt before disconnecting;
                                # DisconnectNamedPipe otherwise discards unread data.
                                while not self.stop.is_set() and time.monotonic()<deadline:
                                    try:
                                        win32file.ReadFile(handle,1)
                                        break
                                    except pywintypes.error as exc:
                                        if exc.winerror not in (232,233):
                                            break
                                    self.stop.wait(.01)
                                break
                        except pywintypes.error as exc:
                            if exc.winerror not in (232,233,109,234):
                                raise
                            if exc.winerror in (109,234):
                                break
                        self.stop.wait(.01)
                    try:
                        win32pipe.DisconnectNamedPipe(handle)
                    except pywintypes.error:
                        pass
            finally:
                handle.Close()
        except Exception as exc:
            self.error = type(exc).__name__ + ': ' + str(exc)
            self.ready.set()

    def start(self):
        self.thread.start()
        if not self.ready.wait(10) or self.error:
            raise RuntimeError(self.error or 'Pipe startup timeout')

    def close(self):
        self.stop.set()
        self.thread.join(3)
