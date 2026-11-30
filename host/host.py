#!/usr/bin/python3
"""One native-messaging request per process; no socket, shell or cookie access."""
import json, os, re, shutil, signal, struct, subprocess, sys, tempfile, stat, time
from pathlib import Path
BASE = Path(__file__).resolve().parent.parent
WINDOWS = os.name == 'nt'
YTDLP = BASE / ('venv/Scripts/yt-dlp.exe' if WINDOWS else 'venv/bin/yt-dlp')
QUALITIES = (360, 480, 720, 1080, 1440, 2160)
if WINDOWS:
    import msvcrt
    for stream in (sys.stdin, sys.stdout): msvcrt.setmode(stream.fileno(), os.O_BINARY)
    config = BASE / 'host/windows-path.json'
    if config.is_file():
        paths=json.loads(config.read_text(encoding='utf-8')); paths=[paths] if isinstance(paths,str) else paths
        os.environ['PATH'] = os.pathsep.join(paths + [os.environ.get('PATH','')])
MAX_MESSAGE = 16384
ID = re.compile(r'[A-Za-z0-9_-]{11}\Z')
CHILD = None

def send(message):
    data = json.dumps(message, ensure_ascii=False).encode('utf-8')
    sys.stdout.buffer.write(struct.pack('<I', len(data)) + data)
    sys.stdout.buffer.flush()

def read_exact(n):
    data = bytearray()
    while len(data) < n:
        part = sys.stdin.buffer.read(n-len(data))
        if not part: raise ValueError('Неполное сообщение.')
        data.extend(part)
    return bytes(data)

def receive():
    size = struct.unpack('<I', read_exact(4))[0]
    if not 0 < size <= MAX_MESSAGE: raise ValueError('Недопустимый размер сообщения.')
    message = json.loads(read_exact(size))
    if not isinstance(message, dict): raise ValueError('Ожидался JSON-объект.')
    return message

def command_output(args):
    return subprocess.check_output(args, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', timeout=15).strip()

def runtime():
    for name, minimum in [('deno',(2,3)),('node',(22,0))]:
        executable = shutil.which(name, path=os.pathsep.join([str(Path.home()/'.deno/bin'),str(Path.home()/'.local/bin'),'/usr/local/bin','/usr/bin','/bin',os.environ.get('PATH','')]))
        if not executable: continue
        try:
            version=command_output([executable,'--version']).splitlines()[0]
            match=re.search(r'(\d+)\.(\d+)',version)
            if match and tuple(map(int,match.groups())) >= minimum: return name, executable, version
        except (OSError,subprocess.SubprocessError): pass
    raise RuntimeError('Нужен Deno ≥ 2.3 или Node.js ≥ 22. Запустите install.sh повторно после установки.')

def folder():
    if WINDOWS:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as k:
                return Path(os.path.expandvars(winreg.QueryValueEx(k,'{374DE290-123F-4565-9164-39C4925E467B}')[0]))/'TubeDrop'
        except OSError: return Path.home()/'Downloads'/'TubeDrop'
    try:
        base = Path(command_output(['xdg-user-dir','DOWNLOAD']))
        if not base.is_absolute(): raise ValueError('bad path')
    except (OSError,subprocess.SubprocessError,ValueError): base=Path.home()/'Downloads'
    return base/'TubeDrop'

def dependencies():
    if not YTDLP.is_file(): raise RuntimeError('yt-dlp не найден. Запустите install.sh.')
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'): raise RuntimeError('FFmpeg не найден. Запустите install.sh.')
    return runtime()

def validate(m):
    if not {'action','id','mode'} <= set(m) or set(m)-{'action','id','mode','quality','folder'} or m.get('action')!='download' or not isinstance(m.get('id'),str) or not ID.fullmatch(m['id']) or m.get('mode') not in ('mp3','mp4'):
        raise ValueError('Недопустимые параметры загрузки.')
    settings(m)
    return m['id'],m['mode']

def settings(m):
    quality=m.get('quality',1080); custom=m.get('folder','')
    if type(quality) is not int or quality not in QUALITIES: raise ValueError('Недопустимое разрешение.')
    if not isinstance(custom,str) or len(custom)>1024 or any(ord(c)<32 for c in custom): raise ValueError('Недопустимая папка.')
    if custom and (not Path(custom).is_absolute() or (WINDOWS and custom.startswith(('\\\\','//')))): raise ValueError('Укажите абсолютный путь к локальной папке.')
    return quality,custom

def output_folder(custom):
    return Path(custom).expanduser() if custom else folder()

def suffix(mode,quality):
    return '' if mode=='mp3' or quality==1080 else f' [{quality}p]'

def terminate_child(proc,force=False):
    try:
        if WINDOWS:
            subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
            if proc.poll() is None: proc.kill()
        else: os.killpg(proc.pid,signal.SIGKILL if force else signal.SIGTERM)
    except (OSError,subprocess.SubprocessError):
        if proc.poll() is None: proc.kill()

def process_group():
    return {} if WINDOWS else {'start_new_session':True}

def build_command(video_id,mode,out,js,quality=1080, turbo=False):
    args=[str(YTDLP),'--ignore-config','--no-playlist','--no-colors','--newline','--progress','--no-simulate','--socket-timeout','20','--retries','3','--fragment-retries','3','--concurrent-fragments','4','--no-overwrites','--match-filter','!is_live','--js-runtimes',js,'--progress-template','download:TD_PROGRESS:%(progress._percent_str)s|%(progress._speed_str)s|%(progress._eta_str)s','--print','after_move:TD_FILE:%(filepath)s','--no-quiet','-P',str(out),'-P','temp:'+str(out/'.tubedrop-temp'/video_id/(mode+str(quality)+('-aria2' if turbo else ''))),'-o','%(title).160B'+suffix(mode,quality)+' [%(id)s].%(ext)s']
    if turbo and mode=='mp4':
        args+=['--downloader','aria2c','--downloader','dash,m3u8:native','--downloader-args','aria2c:--no-conf -x 4 -s 4 -k 2M --summary-interval=1']
    if WINDOWS: args+=['--windows-filenames']
    if mode=='mp3': args+=['-f','ba/b','-x','--audio-format','mp3','--audio-quality','0','--embed-metadata','--embed-thumbnail','--convert-thumbnails','jpg']
    elif mode=='mp4': args+=['-f',f'bv*[height<={quality}]+ba/b[height<={quality}]','-S',f'res:{quality},fps,vcodec:h264,acodec:aac','--merge-output-format','mp4','--remux-video','mp4','--embed-metadata']
    else: raise ValueError('Неизвестный формат.')
    return args+['--','https://www.youtube.com/watch?v='+video_id]

def stop_child(*_):
    global CHILD
    if CHILD and CHILD.poll() is None:
        terminate_child(CHILD)
    raise SystemExit(1)

def has_cover(path):
    info=json.loads(command_output(['ffprobe','-v','error','-show_entries','stream=codec_type,codec_name:stream_disposition=attached_pic','-of','json',str(path)]))
    return any(x.get('codec_type')=='video' and x.get('disposition',{}).get('attached_pic')==1 for x in info.get('streams',[]))

def run_processing(args, timeout=120):
    global CHILD
    CHILD=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',**process_group())
    try:
        output,_=CHILD.communicate(timeout=timeout)
        if CHILD.returncode: raise RuntimeError(output[-1500:] or 'Ошибка обработки обложки.')
    finally:
        if CHILD.poll() is None:
            terminate_child(CHILD,True)
            CHILD.wait()
        CHILD=None

def embed_cover(path, thumbnail, target):
    run_processing(['ffmpeg','-nostdin','-v','error','-n','-i',str(path),'-i',str(thumbnail),'-map','0:a:0','-map','1:v:0','-map_metadata','0','-c:a','copy','-c:v','mjpeg','-id3v2_version','3','-metadata:s:v:0','title=Album cover','-metadata:s:v:0','comment=Cover (front)','-disposition:v:0','attached_pic',str(target)])
    if not has_cover(target): raise RuntimeError('Не удалось записать обложку в MP3.')

def repair_cover(path, video_id, js):
    # Stage on the same filesystem; replace only after a verified successful remux.
    with tempfile.TemporaryDirectory(prefix='.tubedrop-cover-',dir=path.parent) as tmp:
        tmp=Path(tmp)
        run_processing([str(YTDLP),'--ignore-config','--no-playlist','--no-colors','--skip-download','--write-thumbnail','--convert-thumbnails','jpg','--socket-timeout','20','--retries','2','--js-runtimes',js,'-o',str(tmp/'cover.%(ext)s'),'--','https://www.youtube.com/watch?v='+video_id])
        thumbnail=tmp/'cover.jpg'
        if not thumbnail.is_file(): raise RuntimeError('YouTube не предоставил обложку.')
        target=tmp/'covered.mp3'
        embed_cover(path,thumbnail,target)
        os.chmod(target,stat.S_IMODE(path.stat().st_mode))
        os.replace(target,path)

def index_path(out, video_id, mode, quality):
    return out/'.tubedrop-index'/f'{video_id}.{mode}.{quality if mode=="mp4" else 0}.json'

def fingerprint(path):
    st=path.stat()
    return [st.st_size,st.st_mtime_ns]

def write_index(out, video_id, mode, quality, path):
    record=index_path(out,video_id,mode,quality)
    record.parent.mkdir(exist_ok=True)
    if record.parent.is_symlink(): raise OSError('Unsafe index directory')
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=record.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            json.dump({'name':path.name,'stat':fingerprint(path)},f,ensure_ascii=False)
            f.flush();os.fsync(f.fileno())
        except BaseException:
            f.close();tmp.unlink(missing_ok=True);raise
    try: os.replace(tmp,record)
    finally: tmp.unlink(missing_ok=True)

def indexed_file(out, video_id, mode, quality):
    try:
        record=index_path(out,video_id,mode,quality)
        if record.is_symlink() or record.parent.is_symlink(): return None
        data=json.loads(record.read_text(encoding='utf-8'));name=data['name']
        if not isinstance(name,str) or Path(name).name!=name or '/' in name or '\\' in name or not name.endswith('.'+mode): return None
        path=out/name
        if path.is_symlink() or not path.is_file() or fingerprint(path)!=data['stat']: return None
        return path
    except (OSError,ValueError,TypeError,KeyError): return None

def clean_filename(out, path, video_id, mode, quality):
    # Publish a second name atomically without overwriting existing files. Keep the
    # original until the cache index is committed. Filesystems without hardlinks
    # retain the old ID-bearing name instead of risking data loss.
    tail=f' [{video_id}].{mode}'
    if path.parent.resolve()!=out.resolve() or not path.name.endswith(tail) or path.is_symlink(): return path
    stem=path.name[:-len(tail)].rstrip(' .') or 'YouTube'
    for i in range(1,10001):
        target=out/(stem+('' if i==1 else f' ({i})')+'.'+mode)
        try: os.link(path,target)
        except FileExistsError: continue
        except OSError: return path
        try: write_index(out,video_id,mode,quality,target)
        except OSError:
            try: target.unlink()
            except OSError: pass
            return path
        try: path.unlink()
        except OSError: pass
        return target
    return path

def valid_media(path,mode,quality):
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size==0: return False
        info=json.loads(command_output(['ffprobe','-v','error','-show_entries','stream=codec_type,codec_name,height:stream_disposition=attached_pic:format=duration','-of','json',str(path)]))
        streams=info.get('streams',[])
        if float(info.get('format',{}).get('duration',0))<=0: return False
        if mode=='mp3': return any(x.get('codec_type')=='audio' and x.get('codec_name')=='mp3' for x in streams)
        return any(x.get('codec_type')=='audio' for x in streams) and any(x.get('codec_type')=='video' and 0<x.get('height',0)<=quality for x in streams)
    except (OSError,ValueError,TypeError,subprocess.SubprocessError): return False

def cached_file(out, video_id, mode, quality=1080):
    indexed=indexed_file(out,video_id,mode,quality)
    if indexed and valid_media(indexed,mode,quality): return indexed
    for path in sorted(out.iterdir()):
        if not path.name.endswith(f'{suffix(mode,quality)} [{video_id}].{mode}'): continue
        if mode=='mp4' and quality==1080 and re.search(r' \[\d+p\] \['+re.escape(video_id)+r'\]\.mp4$',path.name): continue
        if valid_media(path,mode,quality): return path
    return None

def download(m, emit=None):
    global CHILD
    emit=emit or send
    video_id,mode=validate(m)
    quality,custom=settings(m);out=output_folder(custom);out.mkdir(parents=True,exist_ok=True)
    cached=cached_file(out,video_id,mode,quality)
    if cached:
        if mode=='mp3' and not has_cover(cached):
            name,executable,_=dependencies()
            emit({'type':'status','message':'Добавление обложки без повторной загрузки аудио…'})
            repair_cover(cached,video_id,f'{name}:{executable}')
            if not cached.name.endswith(f' [{video_id}].{mode}'):
                try: write_index(out,video_id,mode,quality,cached)
                except OSError: pass
            emit({'type':'done','message':'Готово (обложка добавлена)','file':str(cached)})
            return
        emit({'type':'done','message':'Готово (локальный кэш)','file':str(cached)})
        return
    name,executable,_=dependencies()
    started=time.monotonic()
    turbo=mode=='mp4' and bool(shutil.which('aria2c'))
    for use_turbo in ([True,False] if turbo else [False]):
        try:
            path,first_progress=transfer(video_id,mode,out,f'{name}:{executable}',quality,use_turbo,emit,started)
            break
        except ExternalDownloadError:
            if not use_turbo: raise
            emit({'type':'status','message':'aria2 не справился; повтор штатным загрузчиком…'})
    if mode=='mp3' and not has_cover(path): raise RuntimeError('MP3 сохранён, но обложка не встроилась. Нажмите MP3 повторно для восстановления обложки.')
    path=clean_filename(out,path,video_id,mode,quality)
    emit({'type':'done','message':f'Готово · {time.monotonic()-started:.1f} с'+(f' (старт: {first_progress:.1f} с)' if first_progress is not None else ''),'file':str(path)})

class ExternalDownloadError(RuntimeError): pass

def parse_progress(line):
    if line.startswith('TD_PROGRESS:'):
        parts=line[len('TD_PROGRESS:'):].split('|')
        match=re.search(r'(\d+(?:\.\d+)?)%',parts[0])
        if not match: return None
        extra=[p.strip() for p in parts[1:] if p.strip() not in ('','NA','N/A','Unknown','None','--:--')]
        return float(match.group(1)), 'Загрузка: '+match.group(0)+(' · '+' · '.join(extra) if extra else '')
    if line.startswith('[#'):
        match=re.search(r'\((\d+)%\)',line)
        if match:
            extra=[m.group(1) for m in re.finditer(r'(?:DL|ETA):([^\s\]]+)',line)]
            return float(match.group(1)), 'Загрузка: '+match.group(1)+'%'+(' · '+' · '.join(extra) if extra else '')
    return None

def transfer(video_id,mode,out,js,quality,turbo,emit,started):
    global CHILD
    emit({'type':'status','message':'Получение информации о ролике…'})
    env=os.environ.copy();env['PYTHONIOENCODING']='utf-8';env['PYTHONUNBUFFERED']='1'
    path=None; errors=[]; stage=None; first_progress=None
    CHILD=subprocess.Popen(build_command(video_id,mode,out,js,quality,turbo),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',env=env,**process_group())
    try:
        for raw in CHILD.stdout:
            line=raw.strip()
            progress=parse_progress(line)
            if progress is not None:
                if first_progress is None: first_progress=time.monotonic()-started
                emit({'type':'progress','percent':progress[0],'message':progress[1]})
            elif line.startswith('[youtube]'):
                newstage='YouTube: получение данных…' if 'Downloading' in line else 'YouTube: обработка данных…'
                if stage!=newstage: emit({'type':'status','message':newstage});stage=newstage
            elif line.startswith('[download] Destination:'):
                emit({'type':'status','message':'Начало загрузки медиапотока…'})
            elif line.startswith('TD_FILE:'): path=Path(line[len('TD_FILE:'):])
            elif line.startswith(('ERROR:','WARNING:')): errors.append(line[:800]);errors=errors[-4:]
            elif line.startswith(('[Merger]','[ExtractAudio]','[VideoRemuxer]','[Metadata]','[EmbedThumbnail]','[ThumbnailsConvertor]','[Fixup')): emit({'type':'status','message':'Обработка FFmpeg…'})
        code=CHILD.wait()
        if code!=0:
            error='\n'.join(errors) or f'yt-dlp завершился с кодом {code}.'
            if turbo and path is None and any('aria2c' in x.lower() for x in errors if x.startswith('ERROR:')): raise ExternalDownloadError(error)
            raise RuntimeError(error)
        if path is None or not path.is_file() or not path.resolve().is_relative_to(out.resolve()): raise RuntimeError('Загрузка не создала подтверждённый файл (возможно, это прямой эфир или недоступный ролик).')
        return path,first_progress
    finally:
        if CHILD.poll() is None:
            terminate_child(CHILD)
            try: CHILD.wait(timeout=5)
            except subprocess.TimeoutExpired:
                terminate_child(CHILD,True)
                CHILD.wait()
        CHILD.stdout.close()
        CHILD=None

def batch(m):
    if set(m)!={'action','ids','mode','quality','folder'} or not isinstance(m.get('ids'),list) or not 1<=len(m['ids'])<=500 or any(not isinstance(i,str) or not ID.fullmatch(i) for i in m['ids']) or m.get('mode') not in ('mp3','mp4'): raise ValueError('Недопустимый список.')
    quality,custom=settings(m);ids=list(dict.fromkeys(m['ids']));failed=[];total=len(ids)
    for index,vid in enumerate(ids):
        def emit(event):
            percent=100 if event.get('type')=='done' else event.get('percent')
            send({'type':'progress','percent':(index+(float(percent)/100 if isinstance(percent,(int,float)) else 0))*100/total,'message':f'{index+1}/{total} · '+event.get('message','')})
        try: download({'action':'download','id':vid,'mode':m['mode'],'quality':quality,'folder':custom},emit)
        except BrokenPipeError: raise
        except Exception as exc: failed.append(f'{vid}: {str(exc)[:180]}')
    send({'type':'done' if not failed else 'error','message':f'Готово: {total-len(failed)}/{total}; ошибок: {len(failed)}'+(' · '+'; '.join(failed[:5]) if failed else '')})

def main():
    expected='chrome-extension://'+(BASE/'host/extension_id.txt').read_text().strip()+'/'
    if len(sys.argv)<2 or sys.argv[1]!=expected: return 1
    signal.signal(signal.SIGTERM,stop_child);signal.signal(signal.SIGINT,stop_child)
    ping=False
    try:
        msg=receive();ping=msg=={'action':'ping'}
        if ping:
            _,_,version=dependencies()
            send({'ok':True,'version':command_output([str(YTDLP),'--version']),'runtime':version,'ffmpeg':command_output(['ffmpeg','-version']).splitlines()[0],'folder':str(folder()),'aria2':bool(shutil.which('aria2c'))})
        elif msg.get('action')=='batch': batch(msg)
        else: download(msg)
    except BrokenPipeError: return 1
    except Exception as e:
        try: send({'ok':False,'error':str(e)[:3500]} if ping else {'type':'error','message':str(e)[:3500]})
        except BrokenPipeError: pass
        return 1
    return 0

if __name__=='__main__': sys.exit(main())
