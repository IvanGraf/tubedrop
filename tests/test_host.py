import importlib.util, io, json, os, struct, tempfile, unittest, subprocess, shutil
from pathlib import Path
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('host',Path(__file__).resolve().parents[1]/'host/host.py')
h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
VID='AbCdEf_123-'
class Input:
    def __init__(self,data): self.buffer=io.BytesIO(data)
class Tests(unittest.TestCase):
    def test_validate(self): self.assertEqual(h.validate({'action':'download','id':VID,'mode':'mp3'}),(VID,'mp3'))
    def test_reject(self):
        for msg in [{'action':'download','id':'--help','mode':'mp3'}, {'action':'download','id':VID,'mode':'exec'}, {'action':'download','id':VID,'mode':'audio'}, {'action':'download','id':VID,'mode':'mp4','path':'/tmp'}, {'action':'download','id':None,'mode':'mp3'}]:
            with self.assertRaises(ValueError): h.validate(msg)
    def test_frame(self):
        data=json.dumps({'action':'ping'}).encode()
        with patch.object(h.sys,'stdin',Input(struct.pack('<I',len(data))+data)): self.assertEqual(h.receive(),{'action':'ping'})
    def test_bad_frame(self):
        for data in [b'',struct.pack('<I',0),struct.pack('<I',65536),struct.pack('<I',8)+b'{}',struct.pack('<I',2)+b'[]']:
            with patch.object(h.sys,'stdin',Input(data)),self.assertRaises(ValueError): h.receive()
    def test_commands(self):
        for mode in ('mp3','mp4'):
            args=h.build_command(VID,mode,Path('/tmp/a b'),'node:/usr/bin/node')
            self.assertEqual(args[-2:],['--','https://www.youtube.com/watch?v='+VID]);self.assertIn('--no-playlist',args);self.assertIn('--ignore-config',args)
            if mode=='mp3':
                self.assertIn('--audio-format',args);self.assertIn('--embed-thumbnail',args);self.assertIn('jpg',args)
            if mode=='mp4': self.assertIn('bv*[height<=1080]+ba/b[height<=1080]',args);self.assertIn('--remux-video',args)
    def fake_download(self,code,create=True):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'out'; exe=Path(d)/'mock-yt-dlp'; path=out/'test.mp3'
            script='#!/usr/bin/python3\nimport sys\nfrom pathlib import Path\nprint("TD_PROGRESS:50.0%",flush=True)\nprint("[ExtractAudio] work",flush=True)\n'
            if create: script+=f'Path({str(path)!r}).write_bytes(b"mock")\nprint({("TD_FILE:"+str(path))!r},flush=True)\n'
            if code: script+='print("ERROR: simulated failure",flush=True)\n'
            script+=f'sys.exit({code})\n';exe.write_text(script);exe.chmod(0o700)
            with patch.object(h,'YTDLP',exe),patch.object(h,'folder',return_value=out),patch.object(h,'dependencies',return_value=('node','/usr/bin/node','v22.0')),patch.object(h,'send') as send,patch.object(h,'has_cover',return_value=True):
                if code or not create:
                    with self.assertRaises(RuntimeError): h.download({'action':'download','id':VID,'mode':'mp3'})
                    self.assertNotIn('done',[x.args[0]['type'] for x in send.call_args_list])
                else:
                    h.download({'action':'download','id':VID,'mode':'mp3'}); msgs=[x.args[0] for x in send.call_args_list]
                    self.assertEqual([x['type'] for x in msgs],['status','progress','status','done']);self.assertEqual(msgs[1]['percent'],50.0);self.assertEqual(msgs[-1]['file'],str(path))
    def test_cache(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d); path=out/f'Test [{VID}].mp3'; path.write_bytes(b'mock')
            info={'streams':[{'codec_type':'audio','codec_name':'mp3'}],'format':{'duration':'10'}}
            with patch.object(h,'folder',return_value=out),patch.object(h,'command_output',return_value=json.dumps(info)),patch.object(h,'dependencies') as deps,patch.object(h,'send') as send,patch.object(h,'has_cover',return_value=True):
                h.download({'action':'download','id':VID,'mode':'mp3'})
                deps.assert_not_called();self.assertEqual(send.call_args.args[0]['file'],str(path))
            with patch.object(h,'command_output',return_value='{}'): self.assertIsNone(h.cached_file(out,VID,'mp3'))
    def test_old_cache_repair(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d); path=out/f'Test [{VID}].mp3'; path.write_bytes(b'old')
            with patch.object(h,'folder',return_value=out),patch.object(h,'cached_file',return_value=path),patch.object(h,'has_cover',return_value=False),patch.object(h,'dependencies',return_value=('node','/usr/bin/node','v22')),patch.object(h,'repair_cover') as repair,patch.object(h,'send') as send:
                h.download({'action':'download','id':VID,'mode':'mp3'})
                repair.assert_called_once_with(path,VID,'node:/usr/bin/node');self.assertEqual(send.call_args.args[0]['type'],'done')
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
    def test_real_cover_and_audio_copy(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d); source=d/'song.mp3'; thumbnail=d/'cover.jpg'; result=d/'covered.mp3'
            subprocess.check_call(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=440:duration=1','-c:a','libmp3lame','-metadata','title=Test song',str(source)])
            subprocess.check_call(['ffmpeg','-v','error','-f','lavfi','-i','color=c=red:s=128x72','-frames:v','1','-threads','1',str(thumbnail)])
            self.assertFalse(h.has_cover(source));h.embed_cover(source,thumbnail,result);self.assertTrue(h.has_cover(result))
            def audio_hash(path): return subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-map','0:a:0','-c','copy','-f','hash','-hash','sha256','-'])
            self.assertEqual(audio_hash(source),audio_hash(result))
            tags=json.loads(h.command_output(['ffprobe','-v','error','-show_entries','format_tags=title','-of','json',str(result)]));self.assertEqual(tags['format']['tags']['title'],'Test song')
    def test_repair_failure_preserves_old(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'old.mp3';path.write_bytes(b'old')
            with patch.object(h,'run_processing',side_effect=RuntimeError('network')):
                with self.assertRaises(RuntimeError): h.repair_cover(path,VID,'node:/usr/bin/node')
            self.assertEqual(path.read_bytes(),b'old');self.assertEqual(list(Path(d).iterdir()),[path])
    def test_quality_settings(self):
        for q in h.QUALITIES:
            args=h.build_command(VID,'mp4',Path('/tmp/a b'),'node:/usr/bin/node',q)
            self.assertIn(f'bv*[height<={q}]+ba/b[height<={q}]',args)
            self.assertIn('--remux-video',args);self.assertNotIn('--recode-video',args)
        for extra in ({'quality':2161},{'quality':True},{'folder':'relative'},{'folder':'/tmp/a\n'}):
            with self.assertRaises(ValueError): h.validate({'action':'download','id':VID,'mode':'mp4',**extra})
    def test_quality_cache_separated(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);lo=out/f'Test [{VID}].mp4';hi=out/f'Test [2160p] [{VID}].mp4'
            lo.write_bytes(b'mock');hi.write_bytes(b'mock')
            def probe(args):
                return json.dumps({'streams':[{'codec_type':'audio'},{'codec_type':'video','height':2160 if '[2160p]' in args[-1] else 480}],'format':{'duration':10}})
            with patch.object(h,'command_output',side_effect=probe):
                self.assertEqual(h.cached_file(out,VID,'mp4',1080),lo)
                self.assertEqual(h.cached_file(out,VID,'mp4',2160),hi)
                self.assertIsNone(h.cached_file(out,VID,'mp4',720))
    def test_batch_dedup_and_continue(self):
        seen=[];messages=[]
        def fake(m,emit):
            seen.append(m)
            if m['id']==VID: raise RuntimeError('unavailable')
            emit({'type':'done','message':'ok'})
        msg={'action':'batch','ids':[VID,VID,'12345678901'],'mode':'mp3','quality':2160,'folder':'/tmp/music'}
        with patch.object(h,'download',side_effect=fake),patch.object(h,'send',side_effect=messages.append): h.batch(msg)
        self.assertEqual([m['id'] for m in seen],[VID,'12345678901']);self.assertEqual(seen[1]['folder'],'/tmp/music');self.assertEqual(messages[-1]['type'],'error');self.assertIn('1/2',messages[-1]['message'])
    def test_batch_rejects_bad_ids(self):
        for ids in ([],['--help'],[VID]*501):
            with self.assertRaises(ValueError): h.batch({'action':'batch','ids':ids,'mode':'mp3','quality':1080,'folder':''})
    def test_turbo_keeps_formats(self):
        for q in h.QUALITIES:
            normal=h.build_command(VID,'mp4',Path('/tmp'),'node:node',q)
            fast=h.build_command(VID,'mp4',Path('/tmp'),'node:node',q,True)
            for option in ('-f','-S','--merge-output-format','--remux-video'):
                self.assertEqual(normal[normal.index(option)+1],fast[fast.index(option)+1])
            self.assertIn('dash,m3u8:native',fast)
            self.assertNotIn('--downloader',normal)
        self.assertNotIn('--downloader',h.build_command(VID,'mp3',Path('/tmp'),'node:node'))
    def test_progress(self):
        self.assertEqual(h.parse_progress('TD_PROGRESS: 3.2%| 2.00MiB/s|00:15'),(3.2,'Загрузка: 3.2% · 2.00MiB/s · 00:15'))
        self.assertEqual(h.parse_progress('[#abcd 4MiB/10MiB(40%) CN:4 DL:2MiB ETA:3s]'),(40.0,'Загрузка: 40% · 2MiB · 3s'))
        self.assertIsNone(h.parse_progress('WARNING: something'))
    def test_turbo_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d); path=out/'video.mp4'; messages=[]
            with patch.object(h,'folder',return_value=out),patch.object(h,'cached_file',return_value=None),patch.object(h,'dependencies',return_value=('node','node','22')),patch.object(h.shutil,'which',return_value='/usr/bin/aria2c'),patch.object(h,'transfer',side_effect=[h.ExternalDownloadError('aria2c failed'),(path,1.0)]) as transfer:
                h.download({'action':'download','id':VID,'mode':'mp4'},messages.append)
                self.assertEqual([x.args[5] for x in transfer.call_args_list],[True,False])
                self.assertEqual(messages[-1]['type'],'done')
    def test_clean_names_and_collisions(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d); a=out/f'Test [{VID}].mp3'; a.write_bytes(b'one'); other='12345678901'
            b=out/f'Test [{other}].mp3'; b.write_bytes(b'two')
            first=h.clean_filename(out,a,VID,'mp3',1080); second=h.clean_filename(out,b,other,'mp3',1080)
            self.assertEqual(first.name,'Test.mp3');self.assertEqual(second.name,'Test (2).mp3')
            self.assertEqual(first.read_bytes(),b'one');self.assertEqual(second.read_bytes(),b'two');self.assertFalse(a.exists());self.assertFalse(b.exists())
            self.assertEqual(h.indexed_file(out,VID,'mp3',2160),first)
            info={'streams':[{'codec_type':'audio','codec_name':'mp3'}],'format':{'duration':'10'}}
            with patch.object(h,'command_output',return_value=json.dumps(info)):
                self.assertEqual(h.cached_file(out,VID,'mp3'),first)
            first.write_bytes(b'replaced');self.assertIsNone(h.indexed_file(out,VID,'mp3',1080))
    def test_clean_failure_preserves_original(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);path=out/f'Test [{VID}].mp4';path.write_bytes(b'original')
            with patch.object(h,'write_index',side_effect=OSError('disk')):
                self.assertEqual(h.clean_filename(out,path,VID,'mp4',1080),path)
            self.assertEqual(path.read_bytes(),b'original');self.assertFalse((out/'Test.mp4').exists())
            with patch.object(h.os,'link',side_effect=OSError('unsupported')):
                self.assertEqual(h.clean_filename(out,path,VID,'mp4',1080),path)
    def test_clean_quality_cache(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);a=out/f'Test [{VID}].mp4';b=out/f'Test [2160p] [{VID}].mp4'
            a.write_bytes(b'lo');b.write_bytes(b'hi')
            lo=h.clean_filename(out,a,VID,'mp4',1080);hi=h.clean_filename(out,b,VID,'mp4',2160)
            self.assertEqual(lo.name,'Test.mp4');self.assertEqual(hi.name,'Test [2160p].mp4')
            self.assertEqual(h.indexed_file(out,VID,'mp4',1080),lo);self.assertEqual(h.indexed_file(out,VID,'mp4',2160),hi)
            self.assertIsNone(h.indexed_file(out,VID,'mp4',720))
    def test_download_success(self): self.fake_download(0)
    def test_download_failure(self): self.fake_download(1,False)
    def test_missing_file(self): self.fake_download(0,False)
if __name__=='__main__': unittest.main()
