from camtrack.follow import Follower


def test_centred_target_does_not_move():
    assert Follower().update(0.5, 0.5, 1.0) is None


def test_waits_for_settle_then_moves_toward_target():
    f = Follower(settle=1.0, cooldown=0.0)
    assert f.update(0.9, 0.5, 0.0) is None          # just left the dead zone
    assert f.update(0.9, 0.5, 0.5) is None           # still settling
    assert f.update(0.9, 0.5, 1.1) == "right"        # settled, target on the right


def test_cooldown_paces_steps():
    f = Follower(settle=0.0, cooldown=0.5)
    assert f.update(0.1, 0.5, 10.0) == "left"
    assert f.update(0.1, 0.5, 10.2) is None           # within cooldown
    assert f.update(0.1, 0.5, 10.6) == "left"


def test_returning_to_centre_resets_delay():
    f = Follower(settle=1.0)
    f.update(0.9, 0.5, 0.0)
    assert f.update(0.5, 0.5, 0.2) is None            # back to centre
    assert f.update(0.9, 0.5, 0.5) is None            # delay starts over, not carried


def test_vertical_when_it_dominates():
    assert Follower(settle=0.0, cooldown=0.0).update(0.55, 0.95, 1.0) == "down"
