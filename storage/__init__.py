"""Persistent storage package for the MCQs Examination System."""

from storage.json_storage import CorruptedStorageError, JSONStorage, StorageError

__all__ = ["JSONStorage", "StorageError", "CorruptedStorageError"]
