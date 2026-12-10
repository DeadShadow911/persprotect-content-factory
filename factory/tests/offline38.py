"""Fail-closed guard: explicit local commands, inherited by every Python child."""
from contextlib import contextmanager
import contextvars
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(os.environ['FACTORY_TEST_ROOT']).resolve()
WRITE_ROOT=Path(os.environ.get('FACTORY_TEST_WRITE_ROOT',str(ROOT))).resolve()
if WRITE_ROOT not in (ROOT, ROOT.parent):
    raise ValueError('test write root must be factory or its workspace; never another directory')
SCRATCH=ROOT/'.test38'
PYTHON=Path(sys.executable).resolve()
NODE=Path(shutil.which('node')).resolve() if shutil.which('node') else None
POWERSHELL=Path(shutil.which('powershell')).resolve() if shutil.which('powershell') else None
OCR_SHA=hashlib.sha256((ROOT/'ocr_windows.ps1').read_bytes()).hexdigest()
# Trusted ffprobe binaries, fixed at guard start by resolved path (REVIEW-38-r4 #2).
def _trusted_ffprobe():
    """REVIEW-38-r5: trust is pinned once by the top-level runner (bundled Hermes build only, never PATH lookup) and
    inherited verbatim by every child through REQUIRED; a child cannot widen it by changing PATH."""
    pinned=os.environ.get('FACTORY_TEST_FFPROBE')
    if pinned is None:
        pinned=''
        try:
            bundled=Path.home()/'AppData/Local/hermes/tools/ffmpeg-9.0.1-win32-x64/bin/ffprobe.exe'
            if bundled.is_file():
                pinned=str(bundled.resolve())+'|'+hashlib.sha256(bundled.read_bytes()).hexdigest()
        except (RuntimeError,KeyError,OSError):
            pass
        os.environ['FACTORY_TEST_FFPROBE']=pinned
    if not pinned:
        return set()
    path,digest=pinned.rsplit('|',1)
    exe=Path(path)
    return {exe} if exe.is_file() and hashlib.sha256(exe.read_bytes()).hexdigest()==digest else set()
TRUSTED_FFPROBE=_trusted_ffprobe()

def _media_magic(path):
    """The probed file must really be a local PNG/JPEG/WAV (no playlist or protocol text under a media suffix)."""
    head=path.read_bytes()[:12]
    return head.startswith(bytes([0x89,0x50,0x4E,0x47,0x0D,0x0A,0x1A,0x0A])) or head.startswith(bytes([0xFF,0xD8,0xFF])) or (head[:4]==b'RIFF' and head[8:12]==b'WAVE')
DENIED=[]
REQUIRED={k:os.environ[k] for k in ('FACTORY_TEST_ROOT','FACTORY_TEST_CP_ROOT','FACTORY_TEST_DENIAL_DIR','PYTHONPATH')}
REQUIRED.update(PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',FACTORY_SKIP_LIVE='1')
REQUIRED.update({k:os.environ[k] for k in ('TEMP','TMP','LOCALAPPDATA')})
if 'FACTORY_TEST_WRITE_ROOT' in os.environ:
    REQUIRED['FACTORY_TEST_WRITE_ROOT']=str(WRITE_ROOT)
REQUIRED['FACTORY_TEST_FFPROBE']=os.environ['FACTORY_TEST_FFPROBE']
_launch=contextvars.ContextVar('offline38_launch',default=None)
_expected=contextvars.ContextVar('offline38_expected',default=None)
_scripts=json.loads(os.environ.get('FACTORY_TEST_ALLOWED_SCRIPTS','{}'))
_commands=json.loads(os.environ.get('FACTORY_TEST_ALLOWED_COMMANDS','[]'))
_loopback_ports=set()


@contextmanager
def allow_loopback(port):
    """BRIEF-42 HTTP tests only: exact IPv4 loopback port (0 permits bind only). No DNS/outbound."""
    if not isinstance(port,int) or not 0 <= port <= 65535:
        raise ValueError('invalid local test port')
    _loopback_ports.add(port)
    try:yield
    finally:_loopback_ports.discard(port)


def deny(reason):
    entry=dict(pid=os.getpid(),reason=reason,expected=_expected.get() or os.environ.get('FACTORY_TEST_EXPECT_DENIALS'))
    DENIED.append(entry)
    directory=Path(REQUIRED['FACTORY_TEST_DENIAL_DIR'])
    with (directory/(str(os.getpid())+'.jsonl')).open('a',encoding='utf-8') as stream:
        stream.write(json.dumps(entry,ensure_ascii=False)+'\n')
    raise PermissionError('offline38: '+reason)


@contextmanager
def expected_denials(label):
    token=_expected.set(label)
    try:yield
    finally:_expected.reset(token)


def check(path):
    if isinstance(path,(str,bytes,os.PathLike)):
        name=os.fsdecode(path)
        if name.lower() in ('nul',os.devnull.lower(),'\\\\.\\nul'):return
        if not Path(name).resolve().is_relative_to(WRITE_ROOT):deny('write outside test workspace: '+str(Path(name).resolve()))


def register_script(path,role='fake_codex'):
    """Trust these exact fixture bytes, not an arbitrary Python filename."""
    path=Path(path).resolve()
    if not (path.is_relative_to(SCRATCH) or path.is_relative_to(ROOT/'tests')) or role not in ('fake_codex','probe'):
        raise ValueError('only scratch Python fixtures may be registered')
    _scripts[str(path)]=dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),role=role)


@contextmanager
def allow_command(argv):
    """Exact argv for lock/ledger probes and the local Node fake DOM assertion."""
    argv=[str(v) for v in argv]
    exe=Path(argv[0]).resolve()
    if exe!=PYTHON and exe!=NODE:raise ValueError('only local Python/Node test commands')
    _commands.append(argv)
    try:yield
    finally:_commands.remove(argv)


def command_allowed(argv):
    if not isinstance(argv,(list,tuple)) or not argv:deny('unmarked command line')
    argv=[str(v) for v in argv];exe=Path(argv[0]).resolve()
    if exe==PYTHON:
        rest=argv[1:]
        while rest and rest[0] in ('-B','-X'):
            flag=rest.pop(0)
            if flag=='-X' and (not rest or rest.pop(0)!='utf8'):deny('unapproved Python option')
        if not rest or rest[0].startswith('-'):
            if argv in _commands and rest and rest[0]=='-c':return
            deny('unapproved Python options/code: '+repr(argv[1:]))
        script=Path(rest[0]).resolve();args=rest[1:]
        if script in (ROOT/'factory.py',ROOT/'vif.py'):
            if not args:deny('missing local CLI command')
            if script==ROOT/'factory.py':
                # CLI children load factory.py as a top-level module, while
                # the discovery runner uses the factory namespace package.
                import importlib
                F=importlib.import_module('factory')
                if not hasattr(F,'build_parser'):
                    F=importlib.import_module('factory.factory')
                parser=F.build_parser()
            else:
                import vif
                parser=vif.full_parser()
            try:parser.parse_args(args)
            except SystemExit:
                # Existing negative CLI tests intentionally exercise errors.
                pass
            return
        if script==ROOT/'creative_control/module.py':
            if not args or args[0] not in ('catalog','init','validate','questions','plan'):deny('unapproved creative-control argv')
            return
        if script==ROOT/'creative_control/tixu_zoom.py':
            if not args or args[0] not in ('render','status','validate'):deny('unapproved local zoom argv')
            return
        if script==ROOT/'tests/fake_higgsfield.py':
            if not args or args[0] not in ('generate','model','models','auth','account','credits'):deny('unapproved fake Higgsfield argv')
            return
        trusted=_scripts.get(str(script))
        if not trusted or not (script.is_relative_to(SCRATCH) or script.is_relative_to(ROOT/'tests')) or hashlib.sha256(script.read_bytes()).hexdigest()!=trusted['sha256']:
            deny('unregistered Python script: '+str(script))
        if trusted['role']=='fake_codex' and not (args==['login','status'] or (args and args[0]=='exec')):deny('unapproved fake Codex argv')
        if trusted['role']=='probe' and argv not in _commands:deny('unregistered probe arguments')
        return
    if NODE and exe==NODE and argv in _commands:return
    # This script only opens an image for reading and writes OCR to stdout.
    # No -Command, arbitrary script, shell expansion or extra arguments.
    actual=shutil.which(argv[0]) if Path(argv[0]).name==argv[0] else argv[0]
    if POWERSHELL and actual and Path(actual).resolve()==POWERSHELL:
        tail=argv[1:]
        if (len(tail) in (7,8) and tail[:4]==['-NoProfile','-ExecutionPolicy','Bypass','-File'] and
            Path(tail[4]).resolve()==ROOT/'ocr_windows.ps1' and tail[5]=='-Path' and
            Path(tail[6]).resolve().is_relative_to(ROOT) and (len(tail)==7 or tail[7]=='-Structured') and
            hashlib.sha256((ROOT/'ocr_windows.ps1').read_bytes()).hexdigest()==OCR_SHA):
            return
    # Claude 07.10 (Fix-3): tixu_zoom finds the bundled Hermes ffprobe on its own. A read-only probe of a synthetic
    # fixture inside the private scratch dir is local and side-effect free; any other ffprobe/ffmpeg call stays denied.
    # REVIEW-38-r4 #2: only the trusted binary (bundled Hermes build or the one on PATH, by resolved path) and only an
    # existing local synthetic image/audio file — no other executable named ffprobe, no URLs/playlists/devices.
    probe_input=Path(argv[7]) if len(argv)==8 else None
    if (exe in TRUSTED_FFPROBE and argv[1:7]==['-v','error','-show_streams','-show_format','-of','json']
            and probe_input is not None and probe_input.resolve().is_relative_to(SCRATCH) and probe_input.is_file()
            and probe_input.name.startswith('TEST-') and probe_input.suffix.lower() in ('.png','.jpg','.jpeg','.wav')
            and _media_magic(probe_input)):
        return
    deny('unmarked external executable/arguments: '+repr(argv))


def audit(event,args):
    if event=='open' and args[2] & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):check(args[0])
    elif event in ('os.remove','os.rmdir','os.mkdir','os.chmod','os.utime','os.truncate'):check(args[0])
    elif event in ('os.rename','os.link','os.symlink'):check(args[0]);check(args[1])
    elif event=='shutil.copyfile':check(args[1])
    elif event in ('socket.connect','socket.getaddrinfo','socket.bind','socket.sendto'):
        address = args[0:2] if event=='socket.getaddrinfo' else args[1] if event in ('socket.connect','socket.bind') else None
        if not (address and address[0]=='127.0.0.1' and address[1] in _loopback_ports
                and (address[1] != 0 or event=='socket.bind')):
            deny('network forbidden: '+event)
    elif event in ('os.system','os.posix_spawn','os.spawn','os.startfile','os.startfile/2'):deny('unmarked spawn: '+event)
    elif event=='subprocess.Popen':
        executable,argv,cwd,env=args;permitted=_launch.get()
        if permitted is None:deny('unmarked subprocess boundary: '+str(executable or argv))
        expected_argv=subprocess.list2cmdline(permitted) if isinstance(argv,str) else permitted
        if (expected_argv!=argv or (executable and Path(executable).resolve()!=Path(permitted[0]).resolve()) or
            not env or any(env.get(k)!=v for k,v in REQUIRED.items())):deny('subprocess guard inheritance/argv mismatch')


_original_init=subprocess.Popen.__init__
def guarded_init(self,args,*pos,**kw):
    if pos or kw.get('shell') or kw.get('executable'):deny('shell/positional/alternate executable forbidden')
    command_allowed(args)
    env=dict(os.environ if kw.get('env') is None else kw['env']);env.update(REQUIRED)
    env['FACTORY_TEST_ALLOWED_SCRIPTS']=json.dumps(_scripts)
    env['FACTORY_TEST_ALLOWED_COMMANDS']=json.dumps(_commands)
    expected=_expected.get() or os.environ.get('FACTORY_TEST_EXPECT_DENIALS')
    if expected:env['FACTORY_TEST_EXPECT_DENIALS']=expected
    kw['env']=env;token=_launch.set([str(v) for v in args])
    try:return _original_init(self,args,*pos,**kw)
    finally:_launch.reset(token)

sys.dont_write_bytecode=True
sys.addaudithook(audit)
subprocess.Popen.__init__=guarded_init
import cp_runtime
cp_runtime.SERIAL_ROOT=Path(REQUIRED['FACTORY_TEST_CP_ROOT'])/'codex'
