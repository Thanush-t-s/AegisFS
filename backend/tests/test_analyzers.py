import zlib
import pytest
from backend.app.core.entropy import shannon_entropy, observe_file, entropy_delta
from backend.app.core.magic_bytes import inspect_bytes, inspect_file
from backend.app.models import EntropyObservation
from backend.app.core.filesystem import TrustedFixtureRoot

def test_entropy_fixtures():
    assert shannon_entropy(b"") == 0
    assert shannon_entropy(b"a"*100) == 0
    assert shannon_entropy(bytes(range(256))) == pytest.approx(8)
    assert shannon_entropy(b"aabb") == 1
    assert 0 < shannon_entropy(b"ordinary text "*20) < 8
    assert 0 < shannon_entropy(zlib.compress(b"benign text "*100)) <= 8

def test_file_sample_and_delta(tmp_path):
    p=tmp_path/"data"; p.write_bytes(bytes(range(256))*5)
    root=TrustedFixtureRoot(tmp_path)
    obs=observe_file(p,256,root=root); assert obs.sample_size==256 and obs.bits_per_byte==pytest.approx(8)
    baseline=EntropyObservation(status="available",bits_per_byte=0,sample_size=1)
    assert entropy_delta(baseline,obs)==pytest.approx(8)
    assert entropy_delta(None,obs) is None
    assert observe_file(tmp_path/"missing",4,root=root).status=="unavailable"
    with pytest.raises(ValueError): observe_file(p,0,root=root)

@pytest.mark.parametrize("suffix,data",[(".pdf",b"%PDF-1.7"),(".png",b"\x89PNG\r\n\x1a\n"),(".jpg",b"\xff\xd8\xff"),(".zip",b"PK\x03\x04"),(".docx",b"PK\x05\x06"),(".xlsx",b"PK\x03\x04"),(".gz",b"\x1f\x8b")])
def test_signature_match(suffix,data):
    assert inspect_bytes(data,suffix).status=="match"

def test_signature_states(tmp_path):
    root=TrustedFixtureRoot(tmp_path)
    assert inspect_bytes(b"%P", ".pdf").status=="insufficient"
    assert inspect_bytes(b"bad", ".pdf").status=="mismatch"
    assert inspect_bytes(b"abc", ".txt").status=="unsupported"
    assert inspect_file(tmp_path/"missing.pdf",root=root).status=="unavailable"
    p=tmp_path/"x.pdf"; p.write_bytes(b"%PDF-1.7")
    assert inspect_file(p,root=root).status=="match"
    with pytest.raises(ValueError): inspect_file(p,1,root=root)

def test_directory_and_inaccessible(tmp_path, monkeypatch):
    from pathlib import Path
    root=TrustedFixtureRoot(tmp_path)
    assert observe_file(tmp_path, 10, root=root).status == "unavailable"
    p=tmp_path/"file"; p.write_bytes(b"data")
    def denied(_): raise PermissionError("denied")
    monkeypatch.setattr(Path,"lstat",denied)
    assert observe_file(p,10,root=root).status == "unavailable"
    assert inspect_file(p,root=root).status == "unavailable"

def test_read_is_bounded_and_change_is_reported(tmp_path,monkeypatch):
    from pathlib import Path
    import backend.app.core.sampling as sampling
    p=tmp_path/"file"; p.write_bytes(b"a"*1000)
    root=TrustedFixtureRoot(tmp_path)
    original_open=Path.open
    reads=[]
    class Wrapped:
        def __init__(self, wrapped): self.wrapped=wrapped
        def __enter__(self): return self
        def __exit__(self,*args): self.wrapped.close()
        def fileno(self): return self.wrapped.fileno()
        def read(self,n): reads.append(n); return self.wrapped.read(n)
    def open_tracked(self,*args,**kwargs): return Wrapped(original_open(self,*args,**kwargs))
    monkeypatch.setattr(Path,"open",open_tracked)
    assert observe_file(p,16,root=root).sample_size == 16
    assert reads == [16]
    real_fstat=sampling.os.fstat
    calls=0
    def changing(fd):
        nonlocal calls
        result=real_fstat(fd); calls+=1
        if calls == 2:
            from types import SimpleNamespace
            return SimpleNamespace(st_size=result.st_size+1, st_mtime_ns=result.st_mtime_ns)
        return result
    monkeypatch.setattr(sampling.os,"fstat",changing)
    assert observe_file(p,16,root=root).status == "changed"

def test_sampling_rejects_unbounded_read(tmp_path):
    from backend.app.core.sampling import read_sample
    p=tmp_path/"file"; p.write_bytes(b"data")
    for size in (-1,0,16*1024*1024+1):
        with pytest.raises(ValueError): read_sample(p,size)
