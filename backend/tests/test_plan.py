from app.srs.plan import milestone_offsets, revision_offsets


def test_two_revisions_land_at_the_midpoint_and_the_end():
    assert revision_offsets(30, 2) == [15, 30]


def test_one_revision_lands_on_the_last_day():
    assert revision_offsets(30, 1) == [30]


def test_first_attempts_are_spread_before_the_midpoint():
    offsets = [milestone_offsets(index, 3, 30, 2) for index in range(3)]
    assert offsets[0] == [0, 15, 30]
    assert offsets[1] == [7, 15, 30]
    assert offsets[2] == [14, 15, 30]
