from scripts.tv2_trace_logs import log_position,read_rotated_trace


def test_rotation_keeps_only_the_new_suffix_and_following_files(tmp_path):
    log=tmp_path/'service.log'
    log.write_text('old history\n')
    (tmp_path/'service.log.1').write_text('even older history\n')
    position=log_position(log)
    with log.open('a') as stream: stream.write('trace before rotation\n')
    (tmp_path/'service.log.1').rename(tmp_path/'service.log.2')
    log.rename(tmp_path/'service.log.1')
    log.write_text('trace after rotation\n')
    lines,complete=read_rotated_trace(log,position)
    assert complete
    assert lines==['trace before rotation','trace after rotation']


def test_missing_original_file_is_reported_as_incomplete(tmp_path):
    log=tmp_path/'helper.log'
    log.write_text('old\n')
    position=log_position(log)
    log.rename(tmp_path/'discarded.log')
    log.write_text('new trace\n')
    lines,complete=read_rotated_trace(log,position)
    assert not complete and lines==['new trace']
