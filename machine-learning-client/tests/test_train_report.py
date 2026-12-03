"""Tests for train.py's accuracy report and main, using made-up data."""

import numpy as np
import pytest

import train

RNG = np.random.default_rng(0)


def make_data(people):
    """8 samples of A and B per person, with clearly different features."""
    letters, names, features = [], [], []
    for person in people:
        for letter, offset in (("A", 0.0), ("B", 5.0)):
            for _ in range(8):
                letters.append(letter)
                names.append(person)
                features.append(RNG.normal(offset, 0.1, 63))
    return np.array(features), np.array(letters), np.array(names)


def test_real_model_learns_letters():
    """The real classifier, trained on clear data, predicts its letters."""
    features, letters, _ = make_data(["jack"])
    model = train.fit(features, letters)
    assert list(model.predict(features[[0, -1]])) == ["A", "B"]


def test_cross_validate_and_print(capsys):
    """Every letter gets results, and the table lists each tested letter."""
    features, letters, people = make_data(["jack", "mia"])
    results = train.cross_validate(features, letters, people)
    assert results["A"]["A"] == 16
    assert results["B"]["B"] == 16

    results["C"] = train.Counter()  # a letter with no tests is skipped
    train.print_letters(results)
    out = capsys.readouterr().out
    assert "16/16 (100%)" in out
    assert "\nC " not in out


def test_main_saves_model(mocker, tmp_path, capsys):
    """main trains on all the data and saves the classifier."""
    data_path = tmp_path / "landmarks.csv"
    data_path.write_text("", encoding="utf-8")
    features, letters, people = make_data(["jack", "mia"])
    mocker.patch("train.DATA_PATH", data_path)
    mocker.patch(
        "train.load_samples", return_value=(letters, people, np.zeros((32, 21, 3)))
    )
    mocker.patch("train.hand_features", side_effect=list(features))
    dump = mocker.patch("train.joblib.dump")

    train.main()
    dump.assert_called_once()
    assert "Saved" in capsys.readouterr().out


def test_main_without_data(mocker, tmp_path):
    """main stops if there is no recorded data."""
    mocker.patch("train.DATA_PATH", tmp_path / "missing.csv")
    with pytest.raises(SystemExit):
        train.main()
