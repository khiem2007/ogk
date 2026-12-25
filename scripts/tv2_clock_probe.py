"""Read-only Windows UTC/QPC/tick calibration before timed lab acceptance.

Run with CPython: python scripts/tv2_clock_probe.py > clock-probe.jsonl
Does not adjust clocks, service configuration, accounts or networking.
"""
from __future__ import annotations
import argparse
import ctypes
from ctypes import wintypes
import json
import os
import time


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--samples',type=int,default=61)
    args=parser.parse_args()
    if os.name!='nt' or not 2<=args.samples<=301:
        parser.error('Requires Windows and 2..301 samples')
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    class FileTime(ctypes.Structure):
        _fields_=[('low',wintypes.DWORD),('high',wintypes.DWORD)]
    for name in ('GetSystemTimeAsFileTime','GetSystemTimePreciseAsFileTime'):
        getattr(kernel,name).argtypes=[ctypes.POINTER(FileTime)]
        getattr(kernel,name).restype=None
    kernel.GetTickCount64.argtypes=[]
    kernel.GetTickCount64.restype=ctypes.c_uint64
    for name in ('QueryPerformanceCounter','QueryPerformanceFrequency'):
        getattr(kernel,name).argtypes=[ctypes.POINTER(ctypes.c_int64)]
        getattr(kernel,name).restype=wintypes.BOOL
    frequency=ctypes.c_int64()
    if not kernel.QueryPerformanceFrequency(ctypes.byref(frequency)) or frequency.value<=0:
        raise OSError('Windows performance frequency unavailable')
    kernel.GetSystemTimeAdjustment.argtypes=[ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(wintypes.DWORD),ctypes.POINTER(wintypes.BOOL)]
    kernel.GetSystemTimeAdjustment.restype=wintypes.BOOL
    def native(name):
        result=FileTime()
        getattr(kernel,name)(ctypes.byref(result))
        return ((result.high<<32|result.low)-116444736000000000)*100
    def qpc_ns():
        counter=ctypes.c_int64()
        if not kernel.QueryPerformanceCounter(ctypes.byref(counter)):
            raise ctypes.WinError(ctypes.get_last_error())
        return counter.value*1_000_000_000//frequency.value
    rows=[]
    for index in range(args.samples):
        adjustment,increment,disabled=wintypes.DWORD(),wintypes.DWORD(),wintypes.BOOL()
        if not kernel.GetSystemTimeAdjustment(ctypes.byref(adjustment),ctypes.byref(increment),ctypes.byref(disabled)):
            raise ctypes.WinError(ctypes.get_last_error())
        row={'sample':index,'qpc_ns':qpc_ns(),'python_monotonic_ns':time.monotonic_ns(),
            'tick_ms':kernel.GetTickCount64(),
            'python_wall_ns':time.time_ns(),'basic_wall_ns':native('GetSystemTimeAsFileTime'),
            'precise_wall_ns':native('GetSystemTimePreciseAsFileTime'),
            'adjustment_100ns':adjustment.value,'increment_100ns':increment.value,
            'adjustment_disabled':bool(disabled.value)}
        rows.append(row)
        print(json.dumps(row),flush=True)
        if index+1<args.samples:
            time.sleep(1)
    summary={key:(rows[-1][key]-rows[0][key])/scale for key,scale in (
        ('qpc_ns',1e9),('tick_ms',1000),('python_wall_ns',1e9),('basic_wall_ns',1e9),('precise_wall_ns',1e9))}
    print(json.dumps({'summary_elapsed_seconds':summary,'samples':len(rows),
        'qpc_implementation':'Windows QueryPerformanceCounter()',
        'qpc_frequency_hz':frequency.value,
        'python_monotonic_implementation':time.get_clock_info('monotonic').implementation}),flush=True)


if __name__=='__main__':
    main()
