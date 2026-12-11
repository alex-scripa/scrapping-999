"""Exact aggregate-only R6 blocker-union counter; never evaluates candidate reasons."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass
import math
import os
import sys
import time
from typing import Callable

try:
    from scripts import p02_r8_research_export_r6 as r6
except ModuleNotFoundError:
    # Runtime mounts are a closed flat file set under /runner, not a package tree.
    import p02_r8_research_export_r6 as r6

SEGMENTS = {
    ("APARTMENT", "SALE"): "apartment_sale",
    ("APARTMENT", "RENT_DAILY"): "apartment_rent_daily",
    ("APARTMENT", "RENT_MONTHLY"): "apartment_rent_monthly",
    ("HOUSE", "SALE"): "house_sale",
    ("HOUSE", "RENT_DAILY"): "house_rent_daily",
    ("HOUSE", "RENT_MONTHLY"): "house_rent_monthly",
}


class CountBudgetExceeded(RuntimeError):
    """Raised without exposing or returning a partial pair total."""


class CountInputInvalid(RuntimeError):
    pass


@dataclass(frozen=True)
class CountBudgets:
    max_source_rows: int = 74_698
    max_postings: int = 298_792  # at most 3 address keys plus one coordinate key per row
    dense_threshold: int = 128
    max_dense_bitmap_bytes: int = 64 * 1024 * 1024
    max_dense_build_bytes: int = 512 * 1024 * 1024
    max_dense_word_bytes: int = 4_000_000_000
    max_sparse_member_visits: int = 20_000_000
    max_block_lookups: int = 74_698 * 28
    max_neighbors_per_row: int = 74_698
    max_normalized_key_bytes: int = 128 * 1024 * 1024
    max_count_seconds: int = 2_700
    max_resident_bytes: int = 2 * 1024 * 1024 * 1024
    poll_interval: int = 128


@dataclass
class CountWork:
    source_rows: int = 0
    address_memberships: int = 0
    coordinate_memberships: int = 0
    posting_count: int = 0
    dense_postings: int = 0
    sparse_postings: int = 0
    dense_bitmap_bytes: int = 0
    dense_build_bytes: int = 0
    dense_word_bytes: int = 0
    dense_sparse_overlap_checks: int = 0
    sparse_member_visits: int = 0
    block_lookups: int = 0
    normalized_key_bytes: int = 0
    peak_neighbors_for_one_row: int = 0


@dataclass(frozen=True)
class Posting:
    indices: tuple[int, ...] | None = None
    bitmap: int | None = None
    bitmap_bytes: int = 0


def _default_resident_bytes() -> int:
    try:
        with open("/proc/self/statm", "rt", encoding="ascii") as stream:
            statm = stream.read().split()
        resident_pages = int(statm[1])
        page_size = os.sysconf("SC_PAGE_SIZE")
        return resident_pages * page_size
    except Exception:
        raise CountBudgetExceeded("MEMORY_PROBE_UNAVAILABLE") from None


class _Guard:
    def __init__(self, budgets: CountBudgets, *, monotonic: Callable[[], float],
                 resident_probe: Callable[[], int]):
        self.budgets = budgets
        self.monotonic = monotonic
        self.resident_probe = resident_probe
        self.started = monotonic()
        self.deadline = self.started + budgets.max_count_seconds
        self.checks = 0

    def check(self, *, force: bool = False) -> None:
        self.checks += 1
        if not force and self.checks % self.budgets.poll_interval:
            return
        if self.monotonic() >= self.deadline:
            raise CountBudgetExceeded("COUNT_DEADLINE_EXCEEDED")
        if self.resident_probe() > self.budgets.max_resident_bytes:
            raise CountBudgetExceeded("COUNT_MEMORY_BUDGET_EXCEEDED")


def _normal_text(value) -> str:
    return r6.normalize_text(value)


def _row_block_keys(rows: list[dict], budgets: CountBudgets, work: CountWork,
                    guard: _Guard) -> tuple[list[list[tuple[str, ...]]], list[tuple[int, int] | None], dict, dict]:
    if len(rows) > budgets.max_source_rows:
        raise CountBudgetExceeded("SOURCE_ROW_BUDGET_EXCEEDED")
    rows.sort(key=lambda row: str(row.get("listing_id_internal", "")))
    guard.check(force=True)
    identifiers = [str(row.get("listing_id_internal", "")) for row in rows]
    if any(not value for value in identifiers) or len(set(identifiers)) != len(identifiers):
        raise CountInputInvalid("SOURCE_LISTING_IDS_INVALID")

    address_memberships: list[list[tuple[str, ...]]] = [[] for _ in rows]
    coordinate_cells: list[tuple[int, int] | None] = [None] * len(rows)
    address_blocks: dict[tuple[str, ...], list[int]] = defaultdict(list)
    coordinate_blocks: dict[tuple[int, int], list[int]] = defaultdict(list)
    dlat = math.degrees(r6.COORDINATE_MATCH_METRES / r6.EARTH_RADIUS_METRES)
    dlon = math.degrees(r6.COORDINATE_MATCH_METRES /
                        (r6.EARTH_RADIUS_METRES * math.cos(math.radians(r6.GRID_REFERENCE_LATITUDE_DEGREES))))
    key_bytes = 0
    for index, row in enumerate(rows):
        required = tuple(_normal_text(row.get(field)) for field in
                         ("country_internal", "region_internal", "street_internal", "street_number_internal"))
        if all(required):
            for admin_field in ("city_internal", "locality_internal", "district_internal"):
                admin = _normal_text(row.get(admin_field))
                if admin:
                    key = (*required, admin_field, admin)
                    key_bytes += sum(len(item.encode("utf-8")) for item in key)
                    if key_bytes > budgets.max_normalized_key_bytes:
                        raise CountBudgetExceeded("NORMALIZED_KEY_BUDGET_EXCEEDED")
                    address_blocks[key].append(index)
                    address_memberships[index].append(key)
        lat, lon = r6.finite_decimal(row.get("latitude_internal")), r6.finite_decimal(row.get("longitude_internal"))
        if lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180:
            cell = (math.floor(float(lat) / dlat), math.floor(float(lon) / dlon))
            coordinate_cells[index] = cell
            coordinate_blocks[cell].append(index)
        if (index + 1) % budgets.poll_interval == 0:
            # This phase polls by rows, so bypass the guard's cross-phase throttle.
            guard.check(force=True)
    work.source_rows = len(rows)
    work.address_memberships = sum(map(len, address_memberships))
    work.coordinate_memberships = sum(cell is not None for cell in coordinate_cells)
    work.posting_count = len(address_blocks) + len(coordinate_blocks)
    work.normalized_key_bytes = key_bytes
    if work.posting_count > budgets.max_postings:
        raise CountBudgetExceeded("POSTING_COUNT_BUDGET_EXCEEDED")
    if work.address_memberships + work.coordinate_memberships > budgets.max_postings:
        raise CountBudgetExceeded("POSTING_MEMBERSHIP_BUDGET_EXCEEDED")
    return address_memberships, coordinate_cells, address_blocks, coordinate_blocks


def _budget_postings(blocks: dict, count: int, budgets: CountBudgets,
                     work: CountWork, guard: _Guard) -> dict:
    result = {}
    mask_bytes = (count + 7) // 8
    for key, indices in blocks.items():
        guard.check()
        bitmap = None
        bitmap_size = 0
        if len(indices) >= budgets.dense_threshold and work.dense_bitmap_bytes < budgets.max_dense_bitmap_bytes:
            buffer = bytearray(mask_bytes)
            for index in indices:
                buffer[index >> 3] |= 1 << (index & 7)
            proposed = int.from_bytes(buffer, "little")
            proposed_size = sys.getsizeof(proposed)
            if (work.dense_bitmap_bytes + proposed_size <= budgets.max_dense_bitmap_bytes
                    and work.dense_build_bytes + mask_bytes <= budgets.max_dense_build_bytes):
                bitmap = proposed
                bitmap_size = proposed_size
                work.dense_bitmap_bytes += proposed_size
                work.dense_build_bytes += mask_bytes
                work.dense_postings += 1
            del buffer, proposed
        if bitmap is None:
            # Keep one compact index list; never allocate an int bitmap for small/singleton blocks.
            result[key] = Posting(indices=tuple(indices))
            work.sparse_postings += 1
        else:
            result[key] = Posting(bitmap=bitmap, bitmap_bytes=bitmap_size)
        guard.check()
    return result


def count_blocked_pairs(rows: list[dict], *, budgets: CountBudgets | None = None,
                        monotonic: Callable[[], float] = time.monotonic,
                        resident_probe: Callable[[], int] = _default_resident_bytes) -> tuple[int, dict]:
    """Count R6's exact address/coordinate blocker union; no reasons, DSU, or pair rows."""
    budgets = budgets or CountBudgets()
    guard = _Guard(budgets, monotonic=monotonic, resident_probe=resident_probe)
    guard.check(force=True)
    work = CountWork()
    address_memberships, coordinate_cells, address_blocks, coordinate_blocks = _row_block_keys(
        rows, budgets, work, guard)
    address_postings = _budget_postings(address_blocks, len(rows), budgets, work, guard)
    coordinate_postings = _budget_postings(coordinate_blocks, len(rows), budgets, work, guard)
    coordinate_blocks = address_blocks = None  # release temporary posting lists before scanning rows

    pair_count = 0
    for left, keys in enumerate(address_memberships):
        if len(keys) > 3:
            raise CountBudgetExceeded("ADDRESS_MEMBERSHIP_BUDGET_EXCEEDED")
        dense_union = 0
        sparse_neighbors: set[int] = set()
        work.block_lookups += len(keys)
        for key in keys:
            posting = address_postings[key]
            if posting.bitmap is not None:
                work.dense_word_bytes += posting.bitmap_bytes
                if work.dense_word_bytes > budgets.max_dense_word_bytes:
                    raise CountBudgetExceeded("DENSE_BITMAP_WORK_BUDGET_EXCEEDED")
                dense_union |= posting.bitmap
            else:
                indices = posting.indices or ()
                work.sparse_member_visits += len(indices)
                if work.sparse_member_visits > budgets.max_sparse_member_visits:
                    raise CountBudgetExceeded("SPARSE_POSTING_WORK_BUDGET_EXCEEDED")
                sparse_neighbors.update(index for index in indices if index > left)

        cell = coordinate_cells[left]
        if cell is not None:
            lat_bin, lon_bin = cell
            for lat_offset in range(-2, 3):
                for lon_offset in range(-2, 3):
                    work.block_lookups += 1
                    posting = coordinate_postings.get((lat_bin + lat_offset, lon_bin + lon_offset))
                    if posting is None:
                        continue
                    if posting.bitmap is not None:
                        work.dense_word_bytes += posting.bitmap_bytes
                        if work.dense_word_bytes > budgets.max_dense_word_bytes:
                            raise CountBudgetExceeded("DENSE_BITMAP_WORK_BUDGET_EXCEEDED")
                        dense_union |= posting.bitmap
                    else:
                        indices = posting.indices or ()
                        work.sparse_member_visits += len(indices)
                        if work.sparse_member_visits > budgets.max_sparse_member_visits:
                            raise CountBudgetExceeded("SPARSE_POSTING_WORK_BUDGET_EXCEEDED")
                        sparse_neighbors.update(index for index in indices if index > left)
        if work.block_lookups > budgets.max_block_lookups:
            raise CountBudgetExceeded("BLOCK_LOOKUP_BUDGET_EXCEEDED")
        if len(sparse_neighbors) > budgets.max_neighbors_per_row:
            raise CountBudgetExceeded("NEIGHBOR_SET_BUDGET_EXCEEDED")
        work.peak_neighbors_for_one_row = max(work.peak_neighbors_for_one_row, len(sparse_neighbors))

        dense_count = 0
        if dense_union:
            work.dense_word_bytes += sys.getsizeof(dense_union)
            if work.dense_word_bytes > budgets.max_dense_word_bytes:
                raise CountBudgetExceeded("DENSE_BITMAP_WORK_BUDGET_EXCEEDED")
            dense_count = (dense_union >> (left + 1)).bit_count()
        sparse_count = 0
        for index in sparse_neighbors:
            if dense_union:
                work.dense_sparse_overlap_checks += 1
                shifted_bytes = max(1, (dense_union.bit_length() - index + 7) // 8) + sys.getsizeof(0)
                work.dense_word_bytes += shifted_bytes
                if work.dense_word_bytes > budgets.max_dense_word_bytes:
                    raise CountBudgetExceeded("DENSE_BITMAP_WORK_BUDGET_EXCEEDED")
                if (dense_union >> index) & 1:
                    continue
            sparse_count += 1
            guard.check()
        pair_count += dense_count + sparse_count
        # Call every row; _Guard performs the configured every-128-row probe.
        guard.check()
    guard.check(force=True)
    result_metrics = asdict(work)
    result_metrics["count_elapsed_seconds"] = round(monotonic() - guard.started, 6)
    result_metrics["exact_total"] = True
    return pair_count, result_metrics


def count_source_segments(rows: list[dict]) -> dict[str, int]:
    counts = {name: 0 for name in SEGMENTS.values()}
    for row in rows:
        segment = SEGMENTS.get((row.get("property_type"), row.get("offer_type")))
        if segment is None:
            raise CountInputInvalid("SOURCE_SEGMENT_MISMATCH")
        counts[segment] += 1
    return counts
