"""Bounded LRU In-Memory Latest Quote Cache preventing unbounded 24/7 RAM growth."""

from __future__ import annotations

from collections import OrderedDict

from ims.domain.models.core import QuoteSnapshot


class BoundedQuoteCache:
    def __init__(self, max_entries: int = 1000) -> None:
        if max_entries <= 0:
            raise ValueError("max_entries must be > 0")
        self._max_entries = max_entries
        self._store: OrderedDict[str, QuoteSnapshot] = OrderedDict()

    def put(self, instrument_id: str, quote: QuoteSnapshot) -> None:
        if instrument_id in self._store:
            self._store.move_to_end(instrument_id)
        self._store[instrument_id] = quote
        while len(self._store) > self._max_entries:
            self._store.popitem(last=False)

    def get(self, instrument_id: str) -> QuoteSnapshot | None:
        val = self._store.get(instrument_id)
        if val is not None:
            self._store.move_to_end(instrument_id)
        return val

    def size(self) -> int:
        return len(self._store)
