"""Register the Studio folder on the current user's PATH. No machine edits."""
import sys, shutil, winreg, ctypes
from pathlib import Path
folder=Path(__file__).resolve().parent
remove='--remove' in sys.argv
existing=shutil.which('vikash')
if existing and Path(existing).resolve()!=folder/'vikash.cmd' and not remove:
    sys.exit('Another vikash command already exists. PATH unchanged.')
with winreg.OpenKey(winreg.HKEY_CURRENT_USER,'Environment',0,winreg.KEY_READ|winreg.KEY_SET_VALUE) as key:
    try:old,kind=winreg.QueryValueEx(key,'Path')
    except FileNotFoundError:old,kind='',winreg.REG_EXPAND_SZ
    parts=old.split(';') if old else []
    if remove:parts=[x for x in parts if x!=str(folder)]
    elif str(folder) not in parts:parts.append(str(folder))
    new=';'.join(parts)
    if new!=old:winreg.SetValueEx(key,'Path',0,kind,new)
ctypes.windll.user32.SendMessageTimeoutW(65535,26,0,'Environment',2,2000,None)
print('Registration removed.' if remove else 'Registered vikash. Open a new terminal.')
