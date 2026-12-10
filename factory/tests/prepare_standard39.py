"""Write a local PowerShell environment for standard offline unittest discovery."""
from pathlib import Path
import uuid
root=Path(__file__).resolve().parents[1];scratch=root/'.test38/standard39';runid=uuid.uuid4().hex
for name in ('tmp','localappdata','guard','cp','denials/'+runid):(scratch/name).mkdir(parents=True,exist_ok=True)
(scratch/'guard/sitecustomize.py').write_text('import os\ntry:\n import offline38\n if os.environ.get("FACTORY_STANDARD39")=="1":\n  from standard39_support import install\n  install()\nexcept BaseException:\n os._exit(97)\n',encoding='utf-8')
env=dict(TEMP=str(scratch/'tmp'),TMP=str(scratch/'tmp'),LOCALAPPDATA=str(scratch/'localappdata'),
         FACTORY_TEST_ROOT=str(root),FACTORY_TEST_CP_ROOT=str(scratch/'cp'/runid),FACTORY_TEST_DENIAL_DIR=str(scratch/'denials'/runid),
         FACTORY_CODEX_BIN='__disabled__',VIF_HF_CLI='__disabled__',FACTORY_SKIP_LIVE='1',PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',
         PYTHONPATH=';'.join(map(str,[scratch/'guard',root/'tests',root,root.parent])),FACTORY_STANDARD39='1')
(scratch/'environment.ps1').write_text('\n'.join("$env:"+k+"='"+v.replace("'","''")+"'" for k,v in env.items())+'\n',encoding='utf-8')
