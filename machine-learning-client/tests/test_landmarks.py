"""Tests for landmark features and CSV storage."""

import numpy as np

import landmarks


def make_points():
    """Create 21 landmarks with a nonzero normalization distance."""
    points = np.zeros((21, 3))
    points[9] = [3, 4, 0]
    points[1] = [1, 2, 3]
    return points


def test_hand_features():
    """Center on the wrist and normalize by the knuckle distance."""
    points = make_points()
    points += [10, 20, 30]

    features = landmarks.hand_features(points).reshape(21, 3)

    np.testing.assert_allclose(features[0], [0, 0, 0])
    np.testing.assert_allclose(features[9], [0.6, 0.8, 0])
    np.testing.assert_allclose(features[1], [0.2, 0.4, 0.6])


def test_hand_features_zero_scale():
    """Avoid division by zero when landmarks overlap."""
    points = np.ones((21, 3))

    features = landmarks.hand_features(points)

    np.testing.assert_array_equal(features, np.zeros(63))


def test_mirror_features():
    """Flip x coordinates while preserving y, z, and the input."""
    features = np.arange(126, dtype=float).reshape(2, 63)
    original = features.copy()

    mirrored = landmarks.mirror_features(features)

    expected = original.reshape(2, 21, 3).copy()
    expected[..., 0] *= -1

    np.testing.assert_array_equal(mirrored, expected.reshape(2, 63))
    np.testing.assert_array_equal(features, original)


def test_samples_round_trip(tmp_path):
    """Create and append CSV samples without repeating the header."""
    path = tmp_path / "data" / "landmarks.csv"
    points = make_points()

    landmarks.append_samples([("a", "alice", points)], path=path)
    landmarks.append_samples([("b", "bob", points)], path=path)

    letters, people, loaded = landmarks.load_samples(path=path)

    assert letters.tolist() == ["A", "B"]
    assert people.tolist() == ["alice", "bob"]
    np.testing.assert_allclose(loaded, np.stack([points, points]))

    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3
