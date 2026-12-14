"""Paired incentive experiments and spectator-only forecasts on fresh village histories."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
from random import Random
from statistics import mean

from village import BASE_POLICY, simulate

DEFAULT_FEAR_OFFER = (40, 1140)
DEFAULT_FORECAST_DAYS = 10
DEFAULT_FORECAST_SIZES = (50, 36)
DEFAULT_FORECAST_NAMESPACES = ("fear-default-forecast-calibration", "fear-default-forecast-final-test")


def run_history(task):
    seed, days, prize, invite, policies, purpose, fear = task
    world = simulate(seed, days, prize=prize, invite=invite, policies=policies, fear=fear)
    if purpose == "utility":
        return {"utility": world["utility"]}
    fields = ("started", "accepted", "missed_supper")
    if purpose == "forecast":
        fields += ("public", "arrived")
    else:
        fields += ("reasons", "cash_at_invite", "cash_after_game", "cash_at_deadline")
    evenings = []
    for night in world["evenings"]:
        brief = {field: night[field] for field in fields}
        game = night["game"]
        snapshot = None
        if game:
            snapshot = {"winner": game["winner"]}
            if purpose == "forecast":
                snapshot["forecasts"] = [
                    {"stage": r["stage"], "features": match_features(r["public"], night["public"]),
                     "target": r["target"]} for r in game["forecasts"]]
        brief["game"] = snapshot
        evenings.append(brief)
    purchases = ([{"cost": p["cost"]} for p in world["purchases"]] if purpose == "forecast" else world["purchases"])
    return {"utility": world["utility"], "evenings": evenings, "purchases": purchases}


def seeds(namespace, count):
    rng = Random("night-ledger-village-study-" + namespace)
    return [rng.getrandbits(64) for _ in range(count)]


def summarize(worlds):
    nights = [n for world in worlds for n in world["evenings"]]
    games = [n["game"] for n in nights if n["started"]]
    return {"evenings": len(nights), "games": len(games), "cancellations": len(nights) - len(games),
            "acceptances": sum(sum(n["accepted"]) for n in nights),
            "missed_suppers": sum(len(n["missed_supper"]) for n in nights),
            "purchases": sum(len(w["purchases"]) for w in worlds),
            "coins_spent_on_goals": sum(p["cost"] for w in worlds for p in w["purchases"]),
            "winners": dict(Counter(game["winner"] for game in games))}


def paired_experiment(seed_list, left, right):
    changes, example = [[0, 0] for _ in range(8)], None
    for seed, a, b in zip(seed_list, left, right, strict=True):
        before, after = a["evenings"][0], b["evenings"][0]
        different = []
        for i, (old, new) in enumerate(zip(before["accepted"], after["accepted"], strict=True)):
            if old != new:
                changes[i][int(old)] += 1
                different.append(i)
        if example is None and different and before["started"] != after["started"]:
            i = different[0]
            def record(world, n):
                return {"accepted": n["accepted"][i], "reason": n["reasons"][i], "started": n["started"],
                        "winner": n["game"]["winner"] if n["started"] else None,
                        "cash_before": n["cash_at_invite"][i],
                        "cash_after": (n["cash_after_game"] or n["cash_at_deadline"])[i],
                        "purchases": [p for p in world["purchases"] if p["id"] == i]}
            example = {"seed": seed, "npc_id": i, "left": record(a, before), "right": record(b, after)}
    return {"left": summarize(left), "right": summarize(right),
            "first_evening_no_to_yes": [c[0] for c in changes],
            "first_evening_yes_to_no": [c[1] for c in changes], "example": example}


def match_features(public, invite):
    features = dict(invite)
    history = public["history"]
    features["elapsed_events"] = len(history)
    features["living_count"] = len(public["alive"])
    for i in public["alive"]:
        features[f"alive_{i}"] = 1
    for key in ("day", "time", "minutes_left"):
        if key in public:
            features["match_" + key] = public[key]
    for event in history:
        kind = event["type"]
        key = "events_" + kind
        features[key] = features.get(key, 0) + 1
        if kind == "talk":
            target, actor = event.get("suspect"), event.get("seat")
            if target is not None:
                flag = event.get("result") or "accused"
                for key in [f"{flag}_{target}", f"said_{actor}_{target}"]:
                    features[key] = features.get(key, 0) + 1
                if event["day"] == public["day"]:
                    key = f"today_{flag}_{target}"
                    features[key] = features.get(key, 0) + 1
            if event.get("promise") is not None and event["day"] == public["day"]:
                key = f"pledged_{event['promise']}"
                features[key] = features.get(key, 0) + 1
            if event.get("claim"):
                features[f"claims_{event['claim']}_{actor}"] = 1
        elif kind == "death":
            features[f"revealed_{event['role']}_{event['seat']}"] = 1
        elif kind == "votes":
            for actor, target in event["votes"].items():
                if target is not None:
                    name = f"votes_for_{target}"
                    features[name] = features.get(name, 0) + 1
                    features[f"last_vote_{actor}"] = str(target)
    return features


def prediction_rows(worlds):
    rows = defaultdict(list)
    for world in worlds:
        for night in world["evenings"]:
            invite = night["public"]
            game = night["game"]
            rows["invitation / starts"].append((invite, str(night["started"])))
            rows["invitation / evening result"].append((invite, game["winner"] if game else "no game"))
            for i, choice in enumerate(night["arrived"]):
                features = dict(invite, focal_id=str(i))
                for key, value in invite.items():
                    if key.startswith(f"p{i}_"):
                        features["own_" + key.split("_", 1)[1]] = value
                rows["invitation / individual attends"].append((features, str(choice)))
            if not game:
                continue
            rows["invitation / winner if started"].append((invite, game["winner"]))
            for row in game["forecasts"]:
                public = row["features"]
                stage = "first dawn" if row["stage"] == "dawn" else "before vote"
                target = str(row["target"]) if row["target"] != -1 else "no elimination"
                if row["stage"] == "dawn":
                    rows["invitation / first vote target if started"].append((invite, target))
                rows[stage + " / vote target"].append((public, target))
                rows[stage + " / winner"].append((public, game["winner"]))
    return rows


def assess_forecasts(fit, test):
    from sklearn.ensemble import ExtraTreesClassifier
    from sklearn.feature_extraction import DictVectorizer
    scores = {}
    for name, train_rows in fit.items():
        test_rows = test[name]
        if not test_rows:
            continue
        x, y = zip(*train_rows)
        xt, yt = zip(*test_rows)
        vectorizer = DictVectorizer()
        model = ExtraTreesClassifier(n_estimators=64, min_samples_leaf=3, max_features=0.8,
                                     max_depth=12, n_jobs=3, random_state=197)
        model.fit(vectorizer.fit_transform(x), y)
        probabilities = model.predict_proba(vectorizer.transform(xt))
        counts = Counter(y)
        most_common = counts.most_common(1)[0][0]
        choices = model.classes_[probabilities.argmax(axis=1)]
        labels = set(yt) | set(y)
        def brier(probs, truth):
            return sum((probs.get(k, 0) - (k == truth)) ** 2 for k in labels)
        prior = {k: v / len(y) for k, v in counts.items()}
        scores[name] = {"fit_n": len(y), "test_n": len(yt), "test_counts": dict(Counter(yt)),
                        "modal_prediction": most_common,
                        "modal_accuracy": mean(v == most_common for v in yt),
                        "forecast_accuracy": float((choices == yt).mean()),
                        "forecast_brier": mean(brier(dict(zip(model.classes_, p)), v)
                                               for p, v in zip(probabilities, yt)),
                        "prior_brier": mean(brier(prior, v) for v in yt)}
        if name == "invitation / individual attends":
            scores[name]["all_eight_correct"] = float((choices == yt).reshape(-1, 8).all(axis=1).mean())
            scores[name]["modal_all_eight_correct"] = mean(
                all(v == most_common for v in yt[i:i+8]) for i in range(0, len(yt), 8))
    return scores


def identify_eliminated(fit, test):
    """Forecast the named player separately from the large no-majority class."""
    from sklearn.ensemble import ExtraTreesClassifier
    from sklearn.feature_extraction import DictVectorizer

    def candidates(row):
        x, _ = row
        for who in range(8):
            if not x.get(f"alive_{who}"):
                continue
            f = {"id": str(who), "living": x["living_count"], "day": x["match_day"]}
            for signal in ("accused", "mafia", "clear", "today_accused", "today_mafia",
                           "today_clear", "pledged", "votes_for", "claims_doctor", "claims_detective"):
                f[signal] = x.get(f"{signal}_{who}", 0)
            yield who, f

    results = {}
    for stage in ("first dawn", "before vote"):
        rows = fit[stage + " / vote target"]
        features, labels = [], []
        for row in rows:
            for who, x in candidates(row):
                features.append(x)
                labels.append(str(who) == row[1])
        if len(set(labels)) < 2:
            continue
        vectorizer = DictVectorizer()
        model = ExtraTreesClassifier(n_estimators=64, min_samples_leaf=6, random_state=293, n_jobs=3)
        model.fit(vectorizer.fit_transform(features), labels)
        counts = Counter(label for _, label in rows if label != "no elimination")
        eligible = [row for row in test[stage + " / vote target"] if row[1] != "no elimination"]
        if not eligible:
            continue
        groups = [list(candidates(row)) for row in eligible]
        scores = model.predict_proba(vectorizer.transform([x for group in groups for _, x in group]))[:, 1]
        index = correct = modal_correct = 0
        for group, (_, truth) in zip(groups, eligible):
            ids = [who for who, _ in group]
            guess = ids[int(scores[index:index+len(ids)].argmax())]
            modal = max(ids, key=lambda who: counts[str(who)])
            correct += str(guess) == truth
            modal_correct += str(modal) == truth
            index += len(ids)
        results[stage] = {"elimination_ballots": len(eligible), "forecast_accuracy": correct / len(eligible),
                          "eligible_modal_accuracy": modal_correct / len(eligible)}
    return results


def study(weights, pairs, fit_n, test_n, days, workers, *, fear=False):
    pair_seeds = seeds("intervention", pairs)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        def worlds(deals, offers, roster=weights, purpose="pair", horizon=days):
            return list(pool.map(run_history, [(s, horizon, p, t, roster, purpose, fear)
                                               for s, (p, t) in zip(deals, offers, strict=True)], chunksize=3))
        def fixed(p, t):
            return worlds(pair_seeds, [(p, t)] * pairs)
        early = fixed(8, 1020)
        prize = paired_experiment(pair_seeds, fixed(4, 1020), fixed(12, 1020))
        timing = paired_experiment(pair_seeds, early, fixed(8, 1140))
        def diverse(key, n):
            offers = [(p, t) for t in (1020, 1140) for p in (4, 8, 12)]
            return worlds(seeds(key, n), [offers[i % len(offers)] for i in range(n)], purpose="forecast")
        fit_rows = prediction_rows(diverse("forecast-calibration", fit_n))
        test = diverse("forecast-final-test", test_n)
        mixed_test_summary, test_rows = summarize(test), prediction_rows(test)
        del test
        validation_seeds = seeds("personal-utility", pairs)
        validation_offers = [((4, 8, 12)[i % 3], (1020, 1140)[(i // 3) % 2]) for i in range(pairs)]
        full = worlds(validation_seeds, validation_offers, purpose="utility")
        gains = []
        for i in range(8):
            peers = list(weights)
            peers[i] = BASE_POLICY
            comparison = worlds(validation_seeds, validation_offers, peers, purpose="utility")
            delta = [a["utility"][i] - b["utility"][i] for a, b in zip(full, comparison)]
            gains.append({"npc_id": i, "mean_gain": mean(delta), "better": sum(d > 1e-8 for d in delta),
                          "worse": sum(d < -1e-8 for d in delta)})
        result = {"pairs": pairs, "days": days, "fit_histories": fit_n, "test_histories": test_n,
                  "prize_4_vs_12_at_1700": prize, "time_1700_vs_1900_at_8": timing,
                  "default_conditions": summarize(early), "forecast_test_villages": mixed_test_summary,
                  "forecasts": assess_forecasts(fit_rows, test_rows),
                  "identity_when_vote_eliminates": identify_eliminated(fit_rows, test_rows), "personal_welfare": gains}
        del fit_rows, test_rows
        if fear:
            def default_panel(key, size):
                panel = worlds(seeds(key, size), [DEFAULT_FEAR_OFFER] * size,
                               purpose="forecast", horizon=DEFAULT_FORECAST_DAYS)
                return summarize(panel), prediction_rows(panel)
            default_fit, default_test = DEFAULT_FORECAST_SIZES
            fit_key, test_key = DEFAULT_FORECAST_NAMESPACES
            fit_summary, fit_rows = default_panel(fit_key, default_fit)
            test_summary, test_rows = default_panel(test_key, default_test)
            result["default_offer_forecasts"] = {
                "prize": DEFAULT_FEAR_OFFER[0], "invite": DEFAULT_FEAR_OFFER[1], "days": DEFAULT_FORECAST_DAYS,
                "fit_histories": default_fit, "test_histories": default_test,
                "seed_namespaces": {"fit": "night-ledger-village-study-" + fit_key,
                                    "test": "night-ledger-village-study-" + test_key},
                "fit_villages": fit_summary, "test_villages": test_summary,
                "forecasts": assess_forecasts(fit_rows, test_rows),
                "identity_when_vote_eliminates": identify_eliminated(fit_rows, test_rows),
            }
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fear", action="store_true", help="Run the same held-out study with fear-enabled residents")
    p.add_argument("--checkpoint", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--pairs", type=int, default=60)
    p.add_argument("--fit", type=int, default=180)
    p.add_argument("--test", type=int, default=120)
    p.add_argument("--days", type=int, default=4)
    p.add_argument("--workers", type=int, default=6)
    args = p.parse_args()
    if min(args.pairs, args.fit, args.test, args.days, args.workers) < 1:
        p.error("Study sizes must be positive")
    results = Path(__file__).parent / "results"
    args.checkpoint = args.checkpoint or results / ("fear-policies.json" if args.fear else "village-policies.json")
    args.out = args.out or results / ("fear-village-study.json" if args.fear else "village-study.json")
    raw_checkpoint = args.checkpoint.read_bytes()
    checkpoint = json.loads(raw_checkpoint)
    if args.fear and checkpoint.get("fear") is not True:
        p.error("--fear requires a fear-trained village policy checkpoint")
    result = study(checkpoint["weights"], args.pairs, args.fit, args.test, args.days, args.workers, fear=args.fear)
    if args.fear:
        result.update(fear=True, fear_response=True, learn_tactics=True,
                      calibrated_checkpoint={"file": args.checkpoint.name,
                                             "sha256": hashlib.sha256(raw_checkpoint).hexdigest(),
                                             "training_seed": checkpoint.get("seed")},
                      seed_namespaces={key: "night-ledger-village-study-" + key for key in
                                       ("intervention", "forecast-calibration", "forecast-final-test", "personal-utility")})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {args.out}")
