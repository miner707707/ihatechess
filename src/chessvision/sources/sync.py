"""Bring a player's game history into the local library, fetching only what can still change."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from chessvision.library.store import ArchiveState, Library
from chessvision.pro.entitlement import Entitlements, Feature
from chessvision.sources.base import GameSource, SourceError


@dataclass(frozen=True)
class SyncResult:
    new: int
    months_checked: int
    skipped: int
    error: SourceError | None  # None = finished; otherwise what stopped it (games stored so far are kept)


def sync_user(source: GameSource, library: Library, username: str,
              progress: Callable[[int, int], None] | None = None,
              now: Callable[[], float] = time.time, ent: Entitlements | None = None) -> SyncResult:
    if ent is not None:
        ent.require(Feature.CHESSCOM_SYNC)  # raises ProRequired before anything is fetched
    user = username.lower()
    new = checked = skipped = 0
    try:
        archives = source.archives(username)
    except SourceError as exc:
        return SyncResult(0, 0, 0, exc)
    for i, archive in enumerate(archives, 1):
        state = library.archive_state(source.name, user, archive)
        if state is None or not state.complete:
            try:
                month = source.month(username, archive, state.etag if state else "")
            except SourceError as exc:
                return SyncResult(new, checked, skipped, exc)
            checked += 1
            skipped += month.skipped
            new += library.upsert(month.games)  # one transaction per month: never half a month
            t = int(now())
            library.set_archive_state(ArchiveState(source.name, user, archive, month.etag or (state.etag if state else ""),
                                                   t, source.archive_closed(archive, t)))
        if progress:
            progress(i, len(archives))
    return SyncResult(new, checked, skipped, None)
