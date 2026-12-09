"""Stream only allowlisted public lab progress through one GuestControl session."""
import argparse
import json
from pathlib import Path
import time


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--campaign',choices=('main','extended','profile','final','stability','campaign','lifecycle'),required=True)
    parser.add_argument('--timeout-seconds',type=int,default=4800)
    args=parser.parse_args()
    paths={'main':'tv2-progress.json','extended':'tv2-extended-progress.json',
           'profile':'tv2-profile-progress.json','final':'tv2-final-progress.json','stability':'tv2-stability-progress.json','campaign':'tv2-campaign-progress.json','lifecycle':'tv2-lifecycle-progress.json'}
    path=Path(r'C:\lab')/paths[args.campaign]
    deadline=time.monotonic()+args.timeout_seconds
    previous=None
    while time.monotonic()<deadline:
        try:
            value=json.loads(path.read_text(encoding='utf-8-sig'))
            serialized=json.dumps(value,separators=(',',':'))
            if serialized!=previous:
                print(serialized,flush=True)
                previous=serialized
            if value.get('step') in ('completed','failed') or value.get('completed') is True:
                return
        except (OSError,ValueError):
            pass
        time.sleep(.5)
    raise TimeoutError('Public VM progress observer timed out')


if __name__=='__main__':
    main()
