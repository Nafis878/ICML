"""Restricted loader for legacy (pre-1.6, non-zip) PyTorch checkpoints.

The released LibKGE checkpoints (Ruffinelli et al., ICLR 2020) use the legacy format, which
``torch.load(weights_only=True)`` refuses. ``weights_only=False`` would run arbitrary pickle
code, so this module re-implements the legacy layout with an allow-list unpickler: only
``collections.OrderedDict``, tensor rebuilding, typed storages and LibKGE's ``Config`` (as an
inert attribute holder) can be constructed. Nothing from the file is executed.

Layout (torch/serialization.py, ``_legacy_load``): pickle(magic), pickle(protocol),
pickle(sys_info), pickle(object with persistent storage ids), pickle(list of storage keys), then
for each key: int64 element count followed by the raw little-endian bytes.
"""
import collections
import pickle
import struct

import numpy as np
import torch

_DTYPES = {
    "FloatStorage": np.float32, "DoubleStorage": np.float64, "HalfStorage": np.float16,
    "LongStorage": np.int64, "IntStorage": np.int32, "ShortStorage": np.int16,
    "CharStorage": np.int8, "ByteStorage": np.uint8, "BoolStorage": np.bool_,
}
LEGACY_MAGIC = 0x1950A86A20F9469CFC6C


class Config:
    """Inert stand-in for kge.config.Config (attributes only)."""


class _StorageType:
    def __init__(self, name):
        self.name = name
        self.dtype = _DTYPES[name]


class _Storage:
    def __init__(self, dtype, numel):
        self.dtype, self.numel, self.data = dtype, numel, None


class _LazyTensor:
    def __init__(self, storage, offset, size, stride):
        self.storage, self.offset, self.size, self.stride = storage, offset, tuple(size), tuple(stride)

    def materialise(self):
        a = self.storage.data
        item = a.dtype.itemsize
        if len(self.size) == 0:
            return torch.from_numpy(np.array(a[self.offset]))
        view = np.lib.stride_tricks.as_strided(
            a[self.offset:], shape=self.size, strides=[s * item for s in self.stride])
        return torch.from_numpy(np.array(view))  # copy: writable and contiguous


def _rebuild_tensor_v2(storage, storage_offset, size, stride, requires_grad=False,
                       backward_hooks=None, metadata=None):
    return _LazyTensor(storage, storage_offset, size, stride)


def _reconstructor(cls, base, state):
    if cls is not Config or base is not object:
        raise pickle.UnpicklingError(f"refused reconstructor for {cls!r}")
    return Config()


_ALLOWED = {
    ("collections", "OrderedDict"): collections.OrderedDict,
    ("torch._utils", "_rebuild_tensor_v2"): _rebuild_tensor_v2,
    ("kge.config", "Config"): Config,
    ("copyreg", "_reconstructor"): _reconstructor,
    ("builtins", "object"): object,
}


class _Unpickler(pickle.Unpickler):
    def __init__(self, f, storages):
        super().__init__(f, encoding="utf-8")
        self.storages = storages

    def find_class(self, module, name):
        if module == "torch" and name in _DTYPES:
            return _StorageType(name)
        if (module, name) in _ALLOWED:
            return _ALLOWED[(module, name)]
        raise pickle.UnpicklingError(f"global {module}.{name} is not allowed")

    def persistent_load(self, saved_id):
        typename, storage_type, root_key, location, numel, view_metadata = saved_id
        if typename != "storage" or view_metadata is not None:
            raise pickle.UnpicklingError(f"unsupported persistent id {saved_id[:1]}")
        if root_key not in self.storages:
            self.storages[root_key] = _Storage(storage_type.dtype, numel)
        return self.storages[root_key]


class _Plain(pickle.Unpickler):
    def find_class(self, module, name):
        raise pickle.UnpicklingError(f"global {module}.{name} is not allowed in a header")


def _walk(obj):
    if isinstance(obj, _LazyTensor):
        return obj.materialise()
    if isinstance(obj, collections.OrderedDict):
        return collections.OrderedDict((k, _walk(v)) for k, v in obj.items())
    if isinstance(obj, dict):
        return {k: _walk(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_walk(v) for v in obj]
    if isinstance(obj, tuple):
        return tuple(_walk(v) for v in obj)
    if isinstance(obj, Config):
        obj.__dict__.update({k: _walk(v) for k, v in obj.__dict__.items()})
    return obj


def _load_zip(path):
    """Zip-format checkpoints (PyTorch >= 1.6): torch's own weights-only unpickler, with the inert
    Config stand-in allow-listed under LibKGE's name."""
    Config.__module__ = "kge.config"
    torch.serialization.add_safe_globals([Config])
    try:
        return torch.load(path, map_location="cpu", weights_only=True)
    finally:
        Config.__module__ = __name__


def load(path):
    import zipfile
    if zipfile.is_zipfile(path):
        return _load_zip(path)
    with open(path, "rb") as f:
        if _Plain(f).load() != LEGACY_MAGIC:
            raise ValueError("not a legacy torch checkpoint")
        _Plain(f).load()  # protocol version
        sys_info = _Plain(f).load()
        if not sys_info.get("little_endian", True):
            raise ValueError("big-endian checkpoint")
        storages = {}
        obj = _Unpickler(f, storages).load()
        keys = _Plain(f).load()
        for key in keys:
            st = storages[key]
            (n,) = struct.unpack("<q", f.read(8))
            if n != st.numel:
                raise ValueError(f"storage {key}: size {n} != {st.numel}")
            st.data = np.frombuffer(f.read(n * np.dtype(st.dtype).itemsize), dtype=st.dtype)
    return _walk(obj)
