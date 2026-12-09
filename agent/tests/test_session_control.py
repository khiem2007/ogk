"""Native fallback guard tests; an API success is separate from observation."""
import sys
from types import SimpleNamespace
import pytest
import agent.windows.session_control as control

CHILD='S-1-5-21-1-2-3-1002'


@pytest.fixture
def native(monkeypatch):
    calls=[]
    values={'sid':CHILD,'session':2,'state':0,'groups':[],'caller':('S-1-5-18',0,10)}
    token=SimpleNamespace(Close=lambda:calls.append('close'))
    def info(token,kind):
        return {1:(values['sid'],),2:values['groups'],3:values['session']}[kind]
    security=SimpleNamespace(TokenUser=1,TokenGroups=2,TokenSessionId=3,
        GetTokenInformation=info,ConvertSidToStringSid=lambda sid:sid,
        LookupAccountName=lambda *args:(values['sid'],None,None))
    wts=SimpleNamespace(WTSUserName=5,WTSDomainName=7,WTSConnectState=8,
        WTSQueryUserToken=lambda session:token,
        WTSQuerySessionInformation=lambda server,session,kind:{5:'Child',7:'LAB',8:values['state']}[kind],
        WTSDisconnectSession=lambda server,session,wait:calls.append(('disconnect',session,wait)))
    monkeypatch.setitem(sys.modules,'win32ts',wts)
    monkeypatch.setitem(sys.modules,'win32security',security)
    monkeypatch.setitem(sys.modules,'pywintypes',SimpleNamespace(error=type('NativeError',(Exception,),{})))
    monkeypatch.setattr(control,'identity',lambda pid:values['caller'])
    monkeypatch.setattr(control.wts,'query_user_token',wts.WTSQueryUserToken)
    monkeypatch.setattr(control.wts,'session_information',lambda session,kind,**kwargs:wts.WTSQuerySessionInformation(0,session,kind))
    monkeypatch.setattr(control.wts,'request_disconnect',lambda session:wts.WTSDisconnectSession(0,session,False))
    return control.WindowsSessionControl(CHILD),values,calls


@pytest.mark.parametrize('change',[{'sid':'S-1-5-21-1-2-3-1001'}, {'session':1},
    {'groups':[('S-1-5-32-544',0)]},{'state':4},{'caller':(CHILD,2,10)}])
def test_refuses_parent_admin_reused_session_or_non_system_caller(native,change):
    driver,values,calls=native
    values.update(change)
    with pytest.raises(PermissionError): driver.request_disconnect(2)
    assert not any(isinstance(call,tuple) for call in calls)


def test_session_zero_is_never_targeted(native):
    driver,values,calls=native
    with pytest.raises(PermissionError): driver.request_disconnect(0)
    assert calls==[]


def test_request_and_observation_are_separate_and_sid_is_rechecked(native):
    driver,values,calls=native
    driver.request_disconnect(2)
    assert ('disconnect',2,False) in calls
    assert not driver.disconnected(2)
    values['state']=4
    assert driver.disconnected(2)
    values['sid']='S-1-5-21-1-2-3-1001'
    with pytest.raises(PermissionError): driver.disconnected(2)
