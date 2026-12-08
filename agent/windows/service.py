"""SCM entry point hosted by the explicitly configured CPython executable."""
from __future__ import annotations
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys
import threading

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))

import servicemanager
import win32service
import win32serviceutil


class B05Service(win32serviceutil.ServiceFramework):
    _svc_name_='OpenGuardKidsB05'
    _svc_display_name_='OpenGuard Kids — Windows Agent B05'
    _svc_description_='Visible child-session helper and application enforcement.'

    def __init__(self,args):
        super().__init__(args)
        self.stop=threading.Event()

    def SvcStop(self):
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING,waitHint=180000)
        self.stop.set()

    def SvcDoRun(self):
        from agent.windows.runtime import Runtime
        state=Path(os.environ['ProgramData'])/'OpenGuardKidsB05'
        handler=RotatingFileHandler(state/'service.log',maxBytes=1024*1024,backupCount=3,encoding='utf-8')
        logging.basicConfig(level=logging.INFO,handlers=[handler],format='%(asctime)s %(levelname)s %(message)s')
        try:
            Runtime(state/'config.json',self.stop).run()
        except Exception:
            logging.exception('service_failed')
            logging.shutdown()
            # Ensure SCM observes an actual failure and applies its bounded
            # recovery actions rather than treating an exception as a clean stop.
            os._exit(1)


def main():
    servicemanager.Initialize()
    servicemanager.PrepareToHostSingle(B05Service)
    servicemanager.StartServiceCtrlDispatcher()


if __name__=='__main__':
    main()
