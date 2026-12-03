"""Train the landmark letter classifier on data/landmarks.csv.

    pipenv run python train.py

First it estimates accuracy on people the model hasn't seen: for each person,
it trains on everyone else and tests on them. With only one person it falls
back to a random split, which overestimates real accuracy. Then it trains on
all the data and saves models/landmark_classifier.joblib, which the /predict
route uses to predict letters.
"""

from collections import Counter

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

from landmarks import (
    CLASSIFIER_PATH,
    DATA_PATH,
    hand_features,
    load_samples,
    mirror_features,
)


def make_model():
    """Return a new, untrained classifier."""
    # min_samples_leaf keeps the saved file small (a few MB, so it fits in git)
    # without hurting accuracy on new signers.
    return RandomForestClassifier(
        n_estimators=100, min_samples_leaf=3, random_state=0, n_jobs=-1
    )


def fit(features, letters):
    """Train on the samples plus their mirror images (for left-handed signers)."""
    model = make_model()
    model.fit(
        np.vstack([features, mirror_features(features)]),
        np.concatenate([letters, letters]),
    )
    return model


def test_splits(letters, people):
    """Yield (name, train mask, test mask): one per person, or one random split."""
    names = sorted(set(people))
    if len(names) > 1:
        for name in names:
            yield f"tested on {name}", people != name, people == name
        return
    print("Only one person in the data: using a random 25% split, which")
    print("overestimates accuracy. Record a second person to test properly.\n")
    train_idx, test_idx = train_test_split(
        np.arange(len(letters)), test_size=0.25, random_state=0, stratify=letters
    )
    train, test = np.zeros(len(letters), bool), np.zeros(len(letters), bool)
    train[train_idx], test[test_idx] = True, True
    yield "random split", train, test


def cross_validate(features, letters, people):
    """Print accuracy per split; return {letter: Counter of predictions}."""
    results = {letter: Counter() for letter in sorted(set(letters))}
    for name, train, test in test_splits(letters, people):
        predicted = fit(features[train], letters[train]).predict(features[test])
        correct = int((predicted == letters[test]).sum())
        print(f"{name}: {correct}/{test.sum()} ({correct / test.sum():.0%})")
        for actual, guess in zip(letters[test], predicted):
            results[actual][guess] += 1
    return results


def print_letters(results):
    """Print accuracy per letter, with what each letter was mistaken for."""
    print(f"\n{'letter':<8}{'accuracy':<14}mistaken for")
    for letter, guesses in results.items():
        total = sum(guesses.values())
        if not total:
            continue
        mistakes = ", ".join(
            f"{k}: {v}" for k, v in guesses.most_common() if k != letter
        )
        accuracy = f"{guesses[letter]}/{total} ({guesses[letter] / total:.0%})"
        print(f"{letter:<8}{accuracy:<14}{mistakes}")


def main():
    """Evaluate, then train on everything and save the model."""
    if not DATA_PATH.exists():
        raise SystemExit(f"No data yet: record some with collect.py ({DATA_PATH})")
    letters, people, points = load_samples()
    features = np.array([hand_features(p) for p in points])
    per_person = ", ".join(f"{k}: {v}" for k, v in sorted(Counter(people).items()))
    print(f"{len(letters)} samples, {len(set(letters))} letters ({per_person})\n")

    print_letters(cross_validate(features, letters, people))

    joblib.dump(fit(features, letters), CLASSIFIER_PATH, compress=3)
    print(f"\nSaved {CLASSIFIER_PATH.name}, trained on all {len(letters)} samples.")


if __name__ == "__main__":
    main()
