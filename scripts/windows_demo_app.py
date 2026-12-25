"""Benign executable fixture for the disposable Windows process-block lab."""
import argparse
import time

parser=argparse.ArgumentParser()
parser.add_argument('--wait',type=int,default=120,choices=range(1,301))
args=parser.parse_args()
time.sleep(args.wait)
