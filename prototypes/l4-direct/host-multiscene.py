#!/usr/bin/env python3
"""Exercise the production direct desktop, Wayland clients, dock, app library and keyboard."""
import argparse
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import tempfile
import time


def run(options, runtime):
    out = options.output.resolve()
    out.mkdir(parents=True)
    env = dict(os.environ, SIMULATED_ENABLE='1', XDG_RUNTIME_DIR=str(runtime),
               XDG_CONFIG_HOME=str(out / 'config'), XDG_CACHE_HOME=str(out / 'cache'),
               XDG_STATE_HOME=str(out / 'state'), VK_LAYER_VALIDATE_SYNC='1')
    desktop = runtime / 'desktop.sock'
    clients = []

    def launch(name, argv, **kwargs):
        with (out / (name + '.log')).open('wb') as log:
            return subprocess.Popen(argv, env=env, stdout=log, stderr=subprocess.STDOUT, **kwargs)

    def stop(process):
        if process.poll() is None:
            process.terminate()
        return process.wait(15)

    def ready(path, process):
        deadline = time.monotonic() + 30
        while not path.is_socket():
            if process.poll() is not None:
                raise RuntimeError(f'{process.args[0]} exited before readiness')
            if time.monotonic() >= deadline:
                raise TimeoutError(str(path))
            time.sleep(0.02)

    def control(kind, payload=None):
        argv = ['xr-shellctl', '--socket', desktop, '--request', kind]
        if payload is not None:
            argv += ['--payload', json.dumps(payload)]
        raw = subprocess.check_output(argv, env=env, timeout=10)
        return json.loads(raw)

    def snapshot(stage, accept):
        deadline = time.monotonic() + 45
        while True:
            snap = control('GetSnapshot')['payload']
            nodes = {c['endpoint']: c['node_count'] for c in snap['components']
                     if not c['endpoint'].startswith('xr-shellctl-')}
            if accept(snap, nodes):
                (out / (stage + '.json')).write_text(json.dumps({'nodes': nodes, 'windows': len(snap['windows']),
                    'stats': snap['stats']}, indent=2) + '\n')
                return nodes
            if time.monotonic() >= deadline:
                raise TimeoutError(f'{stage} topology did not converge: {nodes}')
            time.sleep(.12)

    def basic(snap, nodes):
        return len(snap['windows']) == 2 and nodes.get('dock', 0)>0 and nodes.get('system_ui',0)>0

    rd, wr = os.pipe()
    x = launch('xvfb', ['Xvfb','-displayfd',str(wr),'-extension','GLX','-nolisten','tcp','-ac',
                        '-screen','0','1600x1200x24'], pass_fds=(wr,))
    os.close(wr)
    try:
        if not select.select([rd], [], [], 10)[0]:
            raise TimeoutError('Xvfb startup')
        env['DISPLAY'] = ':' + str(int(os.read(rd,32)))
        shell = launch('shell', [options.shell,'--desktop-socket',desktop,'--validation','--target','xcb',
                                 '--theme-control',runtime/'sky.sock'])
        try:
            ready(runtime/'sky.sock', shell)
            bridge = launch('wayland', ['xr-window-server','--socket-name','wayland-l4','--shell-socket',desktop])
            clients.append(bridge)
            ready(runtime/'wayland-l4',bridge)
            env['WAYLAND_DISPLAY']='wayland-l4'
            if options.coplanar_client:
                for idx, kind in enumerate(('front', 'back')):
                    clients.append(launch(kind, [options.coplanar_client, kind]))
                    snapshot(kind+'-mapped', lambda snap, nodes:
                             len(snap['windows']) == idx+1 and
                             all(int(w['last_frame_id']) > 0 for w in snap['windows']))
                wins = control('GetSnapshot')['payload']['windows']
                target = [0., 1.55, -1.5]
                layout = [dict(surface_id=w['surface_id'], window_server_generation=w['window_server_generation'],
                               position_m=target) for w in wins]
                reply = control('WindowIntent', {'intent':'layout', 'windows':layout})
                if reply['type'] != 'IntentAccepted':
                    raise RuntimeError(reply)
                deadline = time.monotonic()+15
                while True:
                    wins = control('GetSnapshot')['payload']['windows']
                    if len(wins) == 2 and all(wins[0][k] == wins[1][k] for k in
                            ('position_m','rotation_degrees','size_m','width','height','curved')):
                        break
                    if time.monotonic() > deadline:
                        raise RuntimeError('SHM windows did not reach the same frame')
                    time.sleep(.03)
                (out/'overlapped.json').write_text(json.dumps(wins,indent=2)+'\n')
                # The layout acknowledgement precedes presentation.
                def capture_after_present(name):
                    baseline=(out/'shell.log').read_bytes().count(b'DIRECT_FRAME ')
                    deadline=time.monotonic()+15
                    while (out/'shell.log').read_bytes().count(b'DIRECT_FRAME ') < baseline+3:
                        if shell.poll() is not None or time.monotonic()>deadline:
                            raise RuntimeError('No frames presented after the SHM layout')
                        time.sleep(.03)
                    subprocess.run(['xwd','-silent','-root','-out',out/(name+'.xwd')],env=env,check=True)
                capture_after_present('pair')
                stop(clients.pop(1))
                snapshot('front-removed',lambda snap,nodes: len(snap['windows'])==1)
                capture_after_present('back')
            else:
                for i in range(2):
                    clients.append(launch('client-'+str(i), ['qemu-static-window']))
                clients.append(launch('dock',['xr-dock','--socket',desktop,'--apps-dir',options.apps]))
                clients.append(launch('system-ui',['xr-system-ui','run','--socket',desktop,'--state-file',out/'ui.json']))
                base = snapshot('three-islands',basic)
                for endpoint,panel in [('dock','launcher'),('system_ui','keyboard')]:
                    reply=control('ComponentIntent',{'endpoint':endpoint,'panel':panel,'intent':'show'})
                    if reply['type']!='IntentAccepted':
                        raise RuntimeError(reply)
                    snapshot(panel, lambda snap,nodes: basic(snap,nodes) and nodes[endpoint]>base[endpoint]
                             and (panel!='keyboard' or snap['system']['panels']['keyboard']))
                # Capture after at least one additional presentation following the scene acknowledgement.
                def frames():
                    return (out/'shell.log').read_bytes().count(b'DIRECT_FRAME ')
                initial=frames()
                deadline=time.monotonic()+15
                while frames()<initial+3:
                    if shell.poll() is not None or time.monotonic()>deadline:
                        raise RuntimeError('No frames presented after keyboard commit')
                    time.sleep(.05)
                subprocess.run(['xwd','-silent','-root','-out',out/'stereo.xwd'],env=env,check=True)
            for client in reversed(clients):
                result=stop(client)
                if result not in (0,-signal.SIGTERM):
                    raise RuntimeError(f'{client.args[0]} exit {result}')
            snapshot('drained',lambda snap,nodes: not snap['windows'] and not nodes)
        finally:
            for client in reversed(clients):
                stop(client)
            result=stop(shell)
        log=(out/'shell.log').read_text()
        if result or 'DIRECT_VALIDATION errors=0 warnings=0' not in log:
            raise RuntimeError('Direct shell failed validation or teardown')
        if desktop.exists() or (runtime/'sky.sock').exists():
            raise RuntimeError('Direct desktop left a socket')
    finally:
        os.close(rd)
        stop(x)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--shell',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--apps',type=Path,default=Path('/usr/share/applications'))
    parser.add_argument('--coplanar-client',type=Path,help='Use the two-source SHM colour fixture at an identical world pose')
    options=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='l4-scene-') as tmp:
        run(options,Path(tmp))
