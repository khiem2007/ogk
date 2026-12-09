import json
import pytest
from scripts.tv2_vm_lifecycle import copy_retained_state,write_json


def test_retained_state_preserves_bytes_without_overwriting_fresh_installer_config(tmp_path):
    source=tmp_path/'retained'
    destination=tmp_path/'fresh'
    source.mkdir(); destination.mkdir()
    (source/'config.json').write_text('old config')
    (destination/'config.json').write_text('fresh config')
    (source/'credentials.dpapi').write_bytes(b'fake encrypted lab credential')
    (source/'nested').mkdir()
    (source/'nested/queue').write_bytes(b'pending request')
    copy_retained_state(source,destination)
    assert (destination/'config.json').read_text()=='fresh config'
    assert (destination/'credentials.dpapi').read_bytes()==(source/'credentials.dpapi').read_bytes()
    assert (destination/'nested/queue').read_bytes()==b'pending request'
    assert (source/'credentials.dpapi').exists()


def test_unexpected_existing_data_is_not_overwritten_and_checkpoint_is_complete_json(tmp_path):
    source=tmp_path/'retained'; source.mkdir()
    destination=tmp_path/'fresh'; destination.mkdir()
    (source/'credentials.dpapi').write_bytes(b'old')
    (destination/'credentials.dpapi').write_bytes(b'existing')
    with pytest.raises(ValueError,match='Unexpected existing state'):
        copy_retained_state(source,destination)
    assert (destination/'credentials.dpapi').read_bytes()==b'existing'
    checkpoint=tmp_path/'checkpoint.json'
    write_json(checkpoint,{'phase':'reboot_requested','device':'fake-device'})
    assert json.loads(checkpoint.read_text())['phase']=='reboot_requested'
    assert not checkpoint.with_suffix('.tmp').exists()
