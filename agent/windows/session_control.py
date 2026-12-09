"""Session 0 fallback, with native identity checks on both sides of disconnect."""
from __future__ import annotations

import os

from agent.windows.pipe import identity
from agent.windows import wts


class WindowsSessionControl:
    def __init__(self, child_sid):
        if not child_sid.startswith('S-1-5-21-'):
            raise ValueError('An explicit standard child SID is required')
        self.child_sid = child_sid

    def _validate(self, session_id):
        if type(session_id) is not int or session_id <= 0:
            raise PermissionError('Cannot disconnect Session 0 or an unknown session')
        if identity(os.getpid())[:2] != ('S-1-5-18', 0):
            raise PermissionError('Fallback requires LocalSystem Session 0')

    def disconnected_child(self):
        """Recover a crash after native disconnect but before result commit."""
        import win32ts,pywintypes
        matches=[]
        try:
            for session in wts.enumerate_sessions():
                if session['SessionId']>0 and session['State']==4:
                    try:
                        if self.disconnected(session['SessionId']):
                            matches.append(session['SessionId'])
                    except PermissionError:
                        continue  # Another account's disconnected session.
        except pywintypes.error as exc:
            raise OSError(exc.winerror,'Native session enumeration failed') from exc
        if len(matches)>1:
            raise PermissionError('Ambiguous disconnected child sessions')
        return matches[0] if matches else None

    def disconnected(self, session_id):
        import pywintypes
        try:
            return self._disconnected(session_id)
        except pywintypes.error as exc:
            raise OSError(exc.winerror, 'Native session observation failed') from exc

    def _disconnected(self, session_id):
        import win32ts, win32security
        self._validate(session_id)
        # WTSQueryUserToken is not available for every disconnected session.
        # Resolve the still-associated account, rather than trusting session ID.
        user = wts.session_information(session_id,5,text=True)
        domain = wts.session_information(session_id,7,text=True)
        if not user:
            return False
        sid = win32security.ConvertSidToStringSid(win32security.LookupAccountName(None, domain+'\\'+user)[0])
        if sid != self.child_sid:
            raise PermissionError('Session no longer belongs to the configured child')
        return wts.session_information(session_id,8) == 4

    def request_disconnect(self, session_id):
        import pywintypes
        try:
            return self._request_disconnect(session_id)
        except pywintypes.error as exc:
            raise OSError(exc.winerror, 'Native session disconnect failed') from exc

    def _request_disconnect(self, session_id):
        import win32ts, win32security
        self._validate(session_id)
        token = wts.query_user_token(session_id)
        try:
            sid = win32security.ConvertSidToStringSid(win32security.GetTokenInformation(token, win32security.TokenUser)[0])
            groups = win32security.GetTokenInformation(token, win32security.TokenGroups)
            if (sid != self.child_sid or win32security.GetTokenInformation(token, win32security.TokenSessionId) != session_id
                    or any(win32security.ConvertSidToStringSid(group[0]) == 'S-1-5-32-544' for group in groups)):
                raise PermissionError('Fallback target must be the configured standard child')
            if wts.session_information(session_id,8) != 0:
                raise PermissionError('Fallback target is no longer active')
            # Nonblocking request: the coordinator observes DISCONNECTED later.
            wts.request_disconnect(session_id)
        finally:
            token.Close()
