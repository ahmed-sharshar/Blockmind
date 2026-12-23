#!/usr/bin/env python3
"""Independent exact feasibility oracle for short original-frame walks.

Frames cannot repeat; capture locations may repeat. This implementation has no
beam, node limit, time limit, or approximate dominance rule. For an exhausted
search, every discarded state is memo-equivalent to a failed state or violates
a necessary optimistic reachable-set condition.
"""
from collections import Counter


def find_side_path(start, adjacency, captures, allowed=None, visible=None,
                   length=6, minimum_captures=3, minimum_visible=0,
                   preferred=None, minimum_preferred=0):
    """Return one exact path or an exhaustive negative certificate summary.

    adjacency: dict node -> iterable neighboring node. Frame IDs are hashable.
    captures: dict node -> original capture ID. Nodes may share capture IDs.
    allowed: side-membership set, potentially covering multiple native regions.
    visible: set of nodes visibly showing ONE fixed target boundary object.
    preferred: optional set of desirable views, e.g. near-horizontal images.
    minimum_preferred: exact required count; try six down to zero externally
        to select the best achievable preferred-view count without a beam.
    Directed graphs are supported mathematically; callers must independently
    ensure reciprocal navigation and symmetric image-overlap measurements.
    """
    allowed = set(adjacency) if allowed is None else set(allowed)
    visible = set() if visible is None else set(visible)
    preferred = set() if preferred is None else set(preferred)
    stats = Counter()
    if start not in allowed or start not in captures or length < 1:
        return {'path': None, 'failure_exhaustively_certified': True,
                'reason': 'invalid_start_or_length', 'stats': dict(stats)}
    # A vertex on a length-N path beginning at start must have graph distance
    # <= N-1 from start. Trimming to this optimistic ball is therefore exact.
    stats['input_allowed_nodes'] = len(allowed)
    reachable = {start}
    frontier = {start}
    for _ in range(length - 1):
        nxt = {n for prev in frontier for n in adjacency.get(prev, ())
               if n in allowed and n not in reachable}
        reachable.update(nxt)
        frontier = nxt
        if not frontier:
            break
    stats['reachable_nodes_within_length_minus_one'] = len(reachable)
    # Compact frame indices avoid huge bit masks based on unrelated scan views.
    nodes = sorted(reachable, key=str)
    ids = {n: i for i, n in enumerate(nodes)}
    graph = {ids[n]: tuple(ids[x] for x in adjacency.get(n, ()) if x in ids) for n in nodes}
    cap = [captures[n] for n in nodes]
    vis = [n in visible for n in nodes]
    pref = [n in preferred for n in nodes]
    failed = set()

    def optimistic_reachable(last, used, remaining):
        """Reachability with the budget, ignoring simplicity among new nodes."""
        reached = set()
        frontier = {last}
        for _ in range(remaining):
            nxt = set()
            for node in frontier:
                for other in graph[node]:
                    if used >> other & 1 or other in reached:
                        continue
                    nxt.add(other)
            reached.update(nxt)
            frontier = nxt
            if not frontier:
                break
        return reached

    def search(path, used, seen_captures, visible_count, preferred_count):
        last = path[-1]
        key = (last, used)
        if key in failed:
            stats['memoized_failed_state_hits'] += 1
            return None
        stats['expanded_states'] += 1
        remaining = length - len(path)
        if remaining == 0:
            if (len(seen_captures) >= minimum_captures and visible_count >= minimum_visible
                    and preferred_count >= minimum_preferred):
                return path
            failed.add(key)
            stats['terminal_requirement_failures'] += 1
            return None
        reachable = optimistic_reachable(last, used, remaining)
        if len(reachable) < remaining:
            failed.add(key)
            stats['pruned_insufficient_distinct_frames'] += 1
            return None
        if len(seen_captures | {cap[x] for x in reachable}) < minimum_captures:
            failed.add(key)
            stats['pruned_insufficient_capture_diversity'] += 1
            return None
        if visible_count + min(remaining, sum(vis[x] for x in reachable)) < minimum_visible:
            failed.add(key)
            stats['pruned_insufficient_target_visibility'] += 1
            return None
        if preferred_count + min(remaining, sum(pref[x] for x in reachable)) < minimum_preferred:
            failed.add(key)
            stats['pruned_insufficient_preferred_views'] += 1
            return None
        choices = [n for n in graph[last] if not (used >> n & 1)]
        # Ordering accelerates discovery but never truncates the search.
        choices.sort(key=lambda n: (-int(vis[n] and visible_count < minimum_visible),
                                    -int(cap[n] not in seen_captures), -int(pref[n]), str(nodes[n])))
        for nxt in choices:
            answer = search(path + [nxt], used | (1 << nxt), seen_captures | {cap[nxt]},
                            min(minimum_visible, visible_count + vis[nxt]),
                            min(minimum_preferred, preferred_count + pref[nxt]))
            if answer is not None:
                return answer
        failed.add(key)
        return None

    first = ids[start]
    answer = search([first], 1 << first, {cap[first]}, int(vis[first]), int(pref[first]))
    stats['failed_memo_states'] = len(failed)
    return {'path': None if answer is None else [nodes[i] for i in answer],
            'failure_exhaustively_certified': answer is None,
            'algorithm': 'exact depth-limited simple-frame DFS; capture revisits permitted',
            'stats': dict(stats)}
