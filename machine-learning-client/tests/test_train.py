"""Tests for classifier training helpers."""

import numpy as np

import train


def test_fit_adds_mirrored_samples(mocker):
    """Train with both original and mirrored poses and matching labels."""
    model = mocker.patch("train.make_model").return_value
    features = np.arange(126, dtype=float).reshape(2, 63)
    letters = np.array(["A", "B"])

    result = train.fit(features, letters)

    assert result is model
    model.fit.assert_called_once()

    actual_features, actual_letters = model.fit.call_args.args

    expected_mirrors = features.reshape(2, 21, 3).copy()
    expected_mirrors[..., 0] *= -1

    np.testing.assert_array_equal(
        actual_features,
        np.vstack([features, expected_mirrors.reshape(2, 63)]),
    )
    np.testing.assert_array_equal(actual_letters, ["A", "B", "A", "B"])


def test_person_splits():
    """Keep each held-out person's samples out of training."""
    letters = np.array(["A", "B", "A", "B"])
    people = np.array(["alice", "alice", "bob", "bob"])

    splits = list(train.test_splits(letters, people))

    assert len(splits) == 2

    for name, train_mask, test_mask in splits:
        person = name.removeprefix("tested on ")

        np.testing.assert_array_equal(test_mask, people == person)
        np.testing.assert_array_equal(train_mask, people != person)
        assert not np.any(train_mask & test_mask)


def test_single_person_split():
    """Use disjoint training and test sets when only one signer exists."""
    letters = np.array(["A", "B"] * 8)
    people = np.array(["alice"] * 16)

    splits = list(train.test_splits(letters, people))

    assert len(splits) == 1
    name, train_mask, test_mask = splits[0]

    assert name == "random split"
    assert train_mask.sum() == 12
    assert test_mask.sum() == 4
    assert not np.any(train_mask & test_mask)
    assert np.all(train_mask | test_mask)
    assert set(letters[test_mask]) == {"A", "B"}
