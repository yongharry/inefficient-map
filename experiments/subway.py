"""Run from the repository root with python -m experiments.subway."""
import csv
from itertools import permutations
from pathlib import Path
from statistics import mean
from time import perf_counter

from inefficient_map_step2 import load_graph
from inefficient_map_step3 import load_scenery
from inefficient_map_step4 import recommend_routes


def main():
    graph = load_graph()
    scenery = load_scenery(graph)
    output = Path(__file__).parent
    bars = []
    with (output / "subway.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["extra_min", "ordered_pairs", "recommended", "percent", "mean_extra_seconds", "mean_gain", "elapsed_seconds"])
        for budget in (0, 1, 5, 10, 15):
            started = perf_counter()
            deltas, gains = [], []
            pairs = 0
            for a, b in permutations(graph, 2):
                pairs += 1
                base, alt = recommend_routes(graph, scenery, a, b, budget)
                if alt:
                    assert alt.seconds <= base.seconds + budget * 60 and alt.score > base.score
                    deltas.append(alt.seconds - base.seconds)
                    gains.append(alt.score - base.score)
            rate = 100 * len(gains) / pairs
            writer.writerow([budget, pairs, len(gains), round(rate, 2), round(mean(deltas), 2) if gains else "",
                             round(mean(gains), 2) if gains else "", round(perf_counter()-started, 4)])
            y = 38 + len(bars) * 28
            bars.append(f'<text x="4" y="{y}">+{budget}분</text><rect x="58" y="{y-12}" width="{rate*10}" height="14" fill="#318358"/><text x="{65+rate*10}" y="{y}">{rate:.2f}%</text>')
    (output / "subway.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="430" height="170"><rect width="100%" height="100%" fill="white"/><text x="4" y="15">허용시간별 풍경 대체 경로 추천 비율</text>'+''.join(bars)+'</svg>', encoding="utf-8")


if __name__ == "__main__":
    main()
