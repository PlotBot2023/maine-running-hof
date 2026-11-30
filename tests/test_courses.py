"""The course tracer's geometry and climb rules (issue #6, item 9). No network: every case is a made-up line."""

from mrhof import courses as c

A, B, C, D = (43.0, -70.0), (43.0, -69.99), (43.0, -69.98), (43.0, -69.97)


def test_stitch_links_pieces_stored_out_of_order_and_backwards():
    line = c.stitch([[A, B], [D, C], [C, B]])           # the third piece comes second and both are reversed
    assert line == [A, B, C, D]


def test_stitch_leaves_out_a_piece_that_does_not_touch():
    far = [(44.0, -70.0), (44.0, -69.99)]
    assert c.stitch([[A, B], far, [B, C]]) == [A, B, C]


def test_chain_uses_a_long_road_only_between_its_turns():
    long_road = [A, B, C, D]
    side = [(43.0, -69.98), (43.01, -69.98)]             # turns off at C
    line = c.chain([long_road, side])
    assert line[0] == A and D not in line and line[-1] == (43.01, -69.98)


def test_trim_keeps_the_finish_and_moves_the_start():
    line = [A, B, C, D]
    total = c.cum(line)[-1]
    out = c.trim(line, total / 2, "finish")
    assert out[-1] == D and abs(c.cum(out)[-1] - total / 2) < 1


def test_climb_ignores_ripples_under_the_threshold():
    assert c.climb([10, 10.4, 10, 10.5, 10], 1.0) == 0
    assert c.climb([10, 15, 12, 20], 1.0) == 13          # 5 up, 3 down, 8 up


def test_checks_compare_every_published_figure():
    rec = {"distance_m": 10000, "start_ft": 22, "finish_ft": 51, "high_ft": 105, "low_ft": 14, "climb_ft": 260}
    line = [A, (43.0898, -70.0)]                          # about 10 km
    got = {k["what"]: k["agrees"] for k in c.checks(rec, line, {"start_ft": 50, "high_ft": 100})}
    assert got == {"course length": True, "start height": False, "highest point": True}
