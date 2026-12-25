import sqlite3
from contextlib import closing
import pytest
from scripts.tv2_lab_preflight import preserve_rows,verify_rows


def test_lab_reauthorization_must_preserve_usage_and_unsent_event_request_ids(tmp_path):
    for name,table in (('usage.sqlite','usage'),('events.sqlite','events'),('requests.sqlite','requests')):
        with closing(sqlite3.connect(tmp_path/name)) as db:
            db.execute('CREATE TABLE '+table+' (id TEXT PRIMARY KEY,body TEXT)')
            db.execute('INSERT INTO '+table+' VALUES (?,?)',(table+'-original','retained'))
            db.commit()
    before=preserve_rows(tmp_path)
    verify_rows(tmp_path,before)
    with closing(sqlite3.connect(tmp_path/'events.sqlite')) as db:
        db.execute("UPDATE events SET id='different-event'")
        db.commit()
    with pytest.raises(RuntimeError,match='usage or queues'):
        verify_rows(tmp_path,before)
