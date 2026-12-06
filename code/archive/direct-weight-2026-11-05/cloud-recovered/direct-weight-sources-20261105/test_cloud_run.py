import io
import json
import time
import socket
import sys

import pytest

import cloud_run


@pytest.mark.skipif(sys.platform != 'linux', reason='Cloud runner uses Linux SO_REUSEADDR semantics')
def test_port_probe_allows_time_wait_but_rejects_live_listener():
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(('127.0.0.1', 0))
        port = listener.getsockname()[1]
        listener.listen()
        with pytest.raises(OSError):
            cloud_run.assert_port_available(port)
        with socket.create_connection(('127.0.0.1', port)) as client:
            client.settimeout(1)
            connection, _ = listener.accept()
            connection.close()
            assert client.recv(1) == b''
    cloud_run.assert_port_available(port)


def test_watchdog_stops_owned_process_without_main_thread_polling():
    stopped=[]
    deadline=cloud_run.ComputeDeadline(.03,stopper=lambda proc: stopped.append(proc))
    with deadline.lock:
        deadline.proc='owned-test-server'
    deadline.thread.join(timeout=1)
    assert deadline.expired.is_set()
    assert stopped==['owned-test-server']
    with pytest.raises(TimeoutError):
        deadline.launch(['must-not-launch'])
    deadline.close()


@pytest.mark.parametrize('terminal,expected', [
    ({'stop':True,'stop_type':'eos'},True),
    ({'stop':True,'stop_type':'limit'},False),
    ({'stop':True,'stopped_eos':True},True),
])
def test_streamed_eos_and_exact_content(monkeypatch,terminal,expected):
    data=b'data: '+json.dumps({'content':'123','stop':False}).encode()+b'\n'
    data+=b'data: '+json.dumps(terminal).encode()+b'\n'
    monkeypatch.setattr(cloud_run.urllib.request,'urlopen',lambda *a,**k: io.BytesIO(data))
    result=cloud_run.complete(1,'prompt')
    assert result['raw']=='123'
    assert result['eos'] is expected


def test_unknown_stream_finish_is_not_counted_as_success(monkeypatch):
    monkeypatch.setattr(cloud_run.urllib.request,'urlopen',lambda *a,**k:io.BytesIO(b'data: {"stop":true}\n'))
    with pytest.raises(RuntimeError,match='Unknown EOS schema'):
        cloud_run.complete(1,'prompt')
