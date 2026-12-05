"""Atomic writes: keep the previous file intact if serialization or disk writes fail."""
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def atomic_output(destination):
    destination=Path(destination)
    descriptor,temporary=tempfile.mkstemp(prefix='.'+destination.stem+'-',suffix=destination.suffix,dir=destination.parent)
    os.close(descriptor)
    try:
        yield Path(temporary)
        with open(temporary,'rb') as stream:os.fsync(stream.fileno())
        os.replace(temporary,destination)
    finally:
        if os.path.exists(temporary):os.unlink(temporary)


def atomic_write(destination,payload):
    with atomic_output(destination) as temporary:
        with temporary.open('wb') as stream:
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
